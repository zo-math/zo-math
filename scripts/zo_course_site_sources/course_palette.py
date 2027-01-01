"""Official ZO Math palette bindings for the Ôn toán 2027 website."""

import re
from pathlib import Path

PALETTE_SOURCE = Path('_design/he_mau_zo_math_thu_nghiem/he-mau-zo-math-nguyen-tac-va-bang-mau.md')

# Keep the old API for current readers, appearance settings and monochrome.
COMPATIBILITY = {
    'red': ('r050', 'r100', 'r300', 'r500', 'r600', 'r750', 'r900'),
    'yellow': ('y050', 'y100', 'y300', 'y500', 'y650', 'y800', 'y900'),
    'gray': ('g050', 'g050', 'g100', 'g300', 'g550', 'g550', 'g750', 'g750', 'g900'),
}
# Remap the swatches on the same root as the semantic and compatibility
# variables so both APIs inherit the same grayscale when the reader opts in.
MONOCHROME = {
    'red': ('g050', 'g100', 'g550', 'g550', 'g750', 'g750', 'g900'),
    'yellow': ('g050', 'g050', 'g100', 'g300', 'g550', 'g750', 'g750'),
}
ROLES = {
    'surface': 'g000', 'subtle': 'g050', 'group': 'g100', 'line': 'g300',
    'muted': 'g550', 'ink': 'g750', 'strong': 'g900',
    'accent': 'r600', 'error': 'r750', 'selected': 'r050', 'focus-gold': 'y800',
    'note': 'y050', 'note-highlight': 'y100',
    'banner': 'r750', 'hover': 'g300', 'hover-inverse': 'g550',
}

KIT = Path('_design/web_2027_mau_dung_chung')
LEGACY = {
    'reading-regions.css': KIT / 'reading-regions.css',
    'production-figures.css': KIT / 'figure-profile-candidate/production-figures.css',
}
# Only in the course projection of the shared kit. Each value has the same
# role throughout the indicated stylesheet.
KIT_BINDINGS = {
    'reading-regions.css': {
        '#fff9e9': 'note', '#6b6359': 'muted', '#dfd7ca': 'line',
        '#f8f5f0': 'subtle', '#ffe9a9': 'note-highlight',
        '#fdeded': 'selected', '#f8bab9': 'r100', '#943b35': 'error',
    },
    'production-figures.css': {
        '#fbfaf8': 'subtle', '#dfd7ca': 'line', '#bf4240': 'accent', '#766f66': 'muted',
    },
    'course-tables.css': {'#f4f3f1': 'subtle', '#766f66': 'muted'},
}

# Color bindings for locally projected page styles that can be newer than a
# source checkpoint. The rest of each stylesheet is left as supplied.
PAGE_STYLE_COLORS = {
    'catalog-notes.css': {
        'color:#922b32;background:#f5e4d9': 'color:var(--zo-course-surface);background:var(--zo-course-ink)',
        '#a42b30': 'var(--zo-course-accent)', '#e5dfd5': 'var(--zo-course-line)',
        '#fff1ce': 'var(--zo-course-note-highlight)', '#675951': 'var(--zo-course-ink)',
        '#b6a89e': 'var(--zo-course-muted)', '#9d2528': 'var(--zo-course-error)',
        '#fffaf0': 'var(--zo-course-note)', '#e5d5ba': 'var(--zo-course-line)',
        '#3e383222': 'color-mix(in srgb, var(--zo-g750) 13.3333%, transparent)',
        '#3e3832': 'var(--zo-course-ink)',
    },
    'guide-hub.css': {
        '#e5dfd7': 'var(--zo-course-line)',
        'rgb(62 58 53 / 6%)': 'color-mix(in srgb, var(--zo-g750) 6%, transparent)',
    },
    'nam-videos.css': {
        '#212121': 'var(--zo-course-strong)', '#f8f5f0': 'var(--zo-course-subtle)',
        '#25221f': 'var(--zo-course-strong)', '#554f48': 'var(--zo-course-ink)',
    },
}


def page_style(name, source):
    for old, new in PAGE_STYLE_COLORS.get(name, {}).items():
        source = re.sub(re.escape(old), lambda _: new, source, flags=re.I)
    return source


def legacy_name(path):
    name = Path(path).name
    return name if 'assets/zo_web_2027/' in path and name in LEGACY else None


def palette(root):
    """Read the prescribed swatches from the Markdown table, without duplicating HEX values."""
    source = (root / PALETTE_SOURCE).read_text(encoding='utf-8')
    values = dict((key.lower(), color.upper()) for key, color in re.findall(
        r'^\|\s*([RGY]\d{3,4})\s*\|\s*\x60(#[0-9a-fA-F]{6})\x60\s*\|', source, re.M))
    required = set(ROLES.values()).union(*COMPATIBILITY.values(), {'g1000'})
    if required - values.keys():
        raise ValueError(f'Missing official ZO Math palette swatches: {sorted(required - values.keys())}')
    return values


def stylesheet(root):
    bindings = [f'  --zo-{name}: {value};' for name, value in palette(root).items()]
    bindings.extend(f'  --zo-course-{name}: var(--zo-{swatch});' for name, swatch in ROLES.items())
    bindings.extend(f'  --zo-{name}-{index}: var(--zo-{swatch});'
                    for name, swatches in COMPATIBILITY.items()
                    for index, swatch in enumerate(swatches, 1))
    mono = [
        f'  --zo-{color}: var(--zo-{gray});'
        for family, grays in MONOCHROME.items()
        for color, gray in zip(COMPATIBILITY[family], grays, strict=True)
    ]
    return (':root {\n' + '\n'.join(bindings) + '\n}\n:root.monochrome {\n'
            + '\n'.join(mono) + '\n}\n').encode('utf-8')


def kit_stylesheet(name, path):
    bindings = KIT_BINDINGS[name]
    source = path.read_text(encoding='utf-8')
    colors = re.compile('|'.join(re.escape(color) for color in bindings), re.I)

    def bind(match):
        name = bindings[match[0].lower()]
        prefix = 'zo' if name == 'r100' else 'zo-course'
        return f'var(--{prefix}-{name})'

    result = colors.sub(bind, source)
    if name == 'reading-regions.css':
        # The course copy lives beside the same already-installed fonts.
        result = result.replace("url('assets/fonts/", "url('fonts/")
        result = result.replace('--theme-gray-3:var(--zo-course-line)', '--theme-gray-3:var(--zo-course-group)')
    return result.encode('utf-8')
