"""Render explicitly selected course pages in a disposable source tree."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

import yaml


def render_entry(site, source, report, *, home_only=False):
    return render_entries(site, [source], report, home_only=home_only)


def source_files_for(site, sources):
    from zo_course_editorial import closure
    root = site.ROOT
    source_files = {file for source in sources for file in closure(root / source, root)}
    source_files.add(root / site.c.HOME / '_data/chuong_trinh.yml')
    for source in sources:
        if source.parent.name in site.c.KEYS and source.parent.name != 'd0':
            for folder in ('giao_dien', 'hinh', 'du_lieu'):
                source_files.update(file for file in (root / source.parent / folder).rglob('*')
                                    if file.is_file() and '__pycache__' not in file.parts)
    return source_files


def render_entries(site, sources, report, *, home_only=False):
    from zo_build_boundary import _strings

    root = site.ROOT
    pages = [source.with_suffix('.html') for source in sources]
    entry = 'd0' if pages == [site.c.PAGES['d0']] else 'home' if pages == [site.c.PAGES['home']] else 'topics'
    source_files = source_files_for(site, sources)
    scratch = root / '.quarto'
    scratch.mkdir(exist_ok=True)
    ignore = shutil.ignore_patterns('__pycache__', '.quarto', '_audit', '_freeze',
                                    '*_files', 'ban_thao*', 'moc_tham_chieu')
    directories = (
        'scripts', 'assets', 'figures', 'images', 'quy_trinh_xay_dung',
        'content/thpt/on_thi_toan_thpt', 'content/support',
        '_design/web_2027_mau_dung_chung', '_design/he_mau_zo_math_thu_nghiem',
        '_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac',
    )
    with tempfile.TemporaryDirectory(prefix=entry+'-', dir=scratch) as temporary:
        mirror = Path(temporary)
        for name in directories:
            shutil.copytree(root / name, mirror / name, ignore=ignore)
        for directory in (root, root / 'content', root / 'content/thpt'):
            target = mirror / directory.relative_to(root)
            for path in directory.iterdir():
                if path.is_file() and (path.suffix in {'.qmd', '.yml', '.yaml', '.scss', '.json', '.toml'}
                                       or path.name in {'CNAME', '.gitignore', '.gitattributes'}):
                    shutil.copy2(path, target / path.name)
        config = mirror / '_quarto.yml'
        settings = yaml.safe_load(config.read_text('utf-8'))
        for ref in _strings(settings['website']['navbar']):
            if ref.endswith('.qmd') and not (mirror / ref).exists():
                link = mirror / ref
                link.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / ref, link)
        settings['project']['render'] = [source.as_posix() for source in sources]
        config.write_text(yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), 'utf-8')
        git_paths = subprocess.check_output(
            ['git', 'rev-parse', '--path-format=absolute', '--git-dir', '--git-path', 'index'],
            cwd=root, text=True, encoding='utf-8',
        ).splitlines()
        index = mirror / 'isolated.index'
        shutil.copy2(git_paths[1], index)
        env = dict(os.environ, GIT_DIR=git_paths[0], GIT_WORK_TREE=str(mirror),
                   GIT_INDEX_FILE=str(index), GIT_OPTIONAL_LOCKS='0')
        env.pop('ZO_COURSE_RAW_HTML_ONLY', None)
        evidence = Path('_audit') / (entry+'-native.json')
        command = [sys.executable, 'scripts/zo_python.py', 'scripts/zo_check_repo.py',
                   'render', *[source.as_posix() for source in sources], '--html-only', '--report', evidence.as_posix()]
        if entry == 'topics':
            command.append('--isolated-batch')
        result = subprocess.run(command, cwd=mirror, env=env, check=False)
        if report and (mirror / evidence).is_file():
            report_path = (root / report).resolve()
            if not report_path.is_relative_to(root / '_audit'):
                raise ValueError('Course build reports belong under _audit')
            report_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(mirror / evidence, report_path)
        if result.returncode:
            if entry == 'topics':
                # Keep the isolated intermediate for diagnosis of a failed adapter.
                # Canonical docs/ has not been touched at this point.
                failed = scratch / ('failed-' + mirror.name)
                if mirror.resolve().parent == scratch.resolve() and not failed.exists():
                    mirror.rename(failed)
                    print('Isolated topic render retained:', failed, flush=True)
            return result.returncode
        # Native output can already be valid when another independent scoped
        # build still holds the final write lock. Retry only the projection,
        # whose source-identity check is repeated on every attempt.
        deadline = time.monotonic() + 300
        try:
            while True:
                try:
                    return project_entries(site, sources, report, mirror, source_files, home_only=home_only)
                except ValueError as exc:
                    if 'giữ khóa ghi course-site-sections.lock' not in str(exc) or time.monotonic() >= deadline:
                        raise
                    print('Native output is ready; waiting for the course write lock.', flush=True)
                    time.sleep(5)
        except (OSError, ValueError, RuntimeError):
            failed = scratch / ('failed-' + mirror.name)
            if mirror.resolve().parent == scratch.resolve() and not failed.exists():
                mirror.rename(failed)
                print('Validated isolated render retained:', failed, flush=True)
            raise


def project_entries(site, sources, report, mirror, source_files, *, home_only=False, continue_on_error=False):
    """Project an isolated native build after the caller has checked every output."""
    from zo_course_site_sections import build_lock, publish_changes

    root = site.ROOT
    scratch = root / '.quarto'
    mirror = Path(mirror).resolve()
    if mirror.parent != scratch.resolve() or not (mirror / 'isolated.index').is_file():
        raise ValueError('Expected an isolated course render tree.')
    pages = [source.with_suffix('.html') for source in sources]
    entry = 'd0' if pages == [site.c.PAGES['d0']] else 'home' if pages == [site.c.PAGES['home']] else 'topics'
    site.validate_render_scope(sources)
    out = mirror / 'docs'
    native = {page: (out / page).read_text('utf-8') for page in pages}
    with build_lock(scratch / 'course-site-sections.lock'):
        if any(path.read_bytes() != (mirror / path.relative_to(root)).read_bytes()
               for path in source_files):
            raise ValueError('Course entry source changed during the isolated render.')
        if home_only:
            return site._project_rendered(sources, report, native, home_only=True)
        changes = {}
        resource_dirs = [Path('assets/zo_web_2027') / entry]
        for page in pages:
            resource_dirs.append(page.parent / 'assets')
            if entry != 'home':
                resource_dirs.append(page.parent / 'hinh')
            if entry == 'topics':
                resource_dirs.extend([page.parent / 'giao_dien', page.parent / 'du_lieu'])
        if entry == 'topics':
            # Only these selected pages ran the native adapters in this tree.
            resource_dirs[0] = Path('assets/zo_web_2027')
        for relative in resource_dirs:
            for file in (out / relative).rglob('*'):
                if file.is_file() and (entry == 'home' or file.suffix.lower() != '.pdf'):
                    dest = site.c.OUT / file.relative_to(out)
                    before = dest.read_bytes() if dest.is_file() else None
                    after = file.read_bytes()
                    if before != after:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        changes[dest] = before, after
        publish_changes(changes)
        from zo_course_site_sections import batch_targets
        with batch_targets(native):
            return site._project_rendered(sources, report, native, continue_on_error=continue_on_error)
