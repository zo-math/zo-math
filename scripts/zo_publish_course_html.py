"""Publish the one current HTML tree. No render or dated acceptance record."""
import json
from pathlib import Path
import zo_publish as p
from zo_publish_current_course import verify_files


def course_pages():
    from zo_course_site_sources import context as c
    from zo_course_site_sources.guidance_content import GUIDES
    return sorted({x.as_posix() for x in [*c.PAGES.values(),c.FOUNDATION]} |
                  {(c.HOME/n).as_posix() for n in
                   ['chuyen-de.html','hanh-trinh-cua-nam.html','cach-hoc.html','da-luu.html',*[g['file'] for g in GUIDES]]})


def require_current_nam_series(root, output):
    """The series is generated from data and a template, without a QMD build."""
    from zo_course_site_sources import context as c
    from zo_course_site_sources import nam_videos
    if Path(root).resolve() != c.ROOT.resolve():
        raise p.ConfigError('The series verifier requires its canonical checkout.')
    episodes = nam_videos.load()
    expected = nam_videos.series_page()
    if output.read_text('utf-8') != expected:
        raise p.ConfigError('Build Hành trình của Nam from its current sources first.')
    from zo_course_ink_assets import BINDINGS, displayed_cover
    bindings = json.loads((root/BINDINGS).read_bytes()) if (root/BINDINGS).exists() else {}
    for name, source in nam_videos.asset_sources(episodes).items():
        target = c.OUT / name
        if not target.is_file():
            raise p.ConfigError('Series resource differs from its current source: ' + name.as_posix())
        actual = target.read_bytes()
        try:
            expected = displayed_cover(c.OUT, target, source.read_bytes(), bindings)
        except (ValueError, OSError) as exc:
            raise p.ConfigError(str(exc)) from exc
        if target.suffix.lower() in {'.json', '.js', '.css'}:
            # The site output normalizer canonicalizes text line endings.
            actual, expected = actual.replace(b'\r\n', b'\n'), expected.replace(b'\r\n', b'\n')
        if actual != expected:
            raise p.ConfigError('Series resource differs from its current source: ' + name.as_posix())


def require_current_catalog(root, output):
    """Check the generated catalog against exactly its live sources and artwork."""
    from zo_course_site_sources import context as c
    from zo_course_site_sources import build as builder
    if Path(root).resolve() != c.ROOT.resolve():
        raise p.ConfigError('The catalog verifier requires its canonical checkout.')
    previous = c.PAGE
    page = c.HOME/'chuyen-de.html'
    squares = {}
    try:
        c.PAGE = page
        expected = c.finish(builder.topics(c.catalog(write_assets=False), square_assets=squares), page)
    except (OSError, ValueError) as exc:
        raise p.ConfigError('Build the catalog from its current sources first.') from exc
    finally:
        c.PAGE = previous
    if output.read_text('utf-8') != expected:
        raise p.ConfigError('Build the catalog from its current sources first.')
    for target, data in squares.items():
        if not target.is_file() or target.read_bytes() != data:
            raise p.ConfigError('Catalog artwork differs from current source: ' + str(target))


def require_current_course_pages(root, pages, known=None):
    """An output receipt alone does not prove the current QMD was built."""
    from zo_course_editorial import closure
    from zo_course_site_sources import context as c
    selected = set(pages) & (set(course_pages()) if known is None else known)
    if not selected:
        return
    record_path = root/c.HOME/'_quy_trinh/ho_so/current_site_build.json'
    try:
        record = json.loads(record_path.read_text('utf-8'))
    except (OSError, ValueError) as exc:
        raise p.ConfigError('Missing valid current course build record.') from exc
    for name in sorted(selected):
        output = root/'docs'/name
        if not output.is_file() or record.get('outputs', {}).get(name) != p.sha256(output):
            raise p.ConfigError('Build the changed course HTML first: '+name)
        if name == (c.HOME/'hanh-trinh-cua-nam.html').as_posix():
            require_current_nam_series(root, output)
            continue
        if name == (c.HOME/'chuyen-de.html').as_posix():
            require_current_catalog(root, output)
            continue
        source = (root/name).with_suffix('.qmd')
        if name.startswith(c.HOME.as_posix() + '/') and not source.is_file():
            source = root/c.HOME/'index.qmd'
        evidence = record.get('page_inputs', {}).get(name, {})
        try:
            inputs = closure(source, root)
        except (OSError, ValueError) as exc:
            raise p.ConfigError('Cannot verify current course source: '+name) from exc
        changed = [path.relative_to(root).as_posix() for path in inputs
                   if evidence.get(path.relative_to(root).as_posix()) != p.sha256(path)]
        if changed:
            raise p.ConfigError('Course source changed since the complete HTML build: '
                                + name + ' (' + ', '.join(sorted(changed)) + ')')


def snapshot(root, target, pages=None, pdfs=None, config=None, retire_course_pdfs=False):
    from zo_course_site_sources import context as c
    from zo_html_dependencies import preview_files
    root=Path(root).resolve();docs=root/'docs';explicit=pages is not None
    known=set(course_pages())
    pages=sorted({p.safe_relative(name,'existing HTML page') for name in pages}) if explicit else sorted(known)
    selected_pdfs={p.safe_relative(name,'existing PDF') for name in (pdfs or [])}
    config = config or {}
    if retire_course_pdfs and not config.get('course_pdfs_paused'):
        raise p.ConfigError('Course PDF publication must be paused before retirement.')
    if any(p.paused_course_pdf(name, config) for name in selected_pdfs):
        raise p.ConfigError('Course PDF publication is paused.')
    if not pages or any(not name.endswith('.html') for name in pages):
        raise p.ConfigError('Select existing HTML output paths.')
    for name in pages:
        if not (docs/name).is_file():
            raise p.ConfigError('Build the changed course HTML first: '+name)
    require_current_course_pages(root, pages, known)
    # Resolve this publication's actual files, not every historical file in docs.
    files=preview_files(root,[docs/name for name in [*pages,*selected_pdfs]])
    for file in list(files):
        if file.suffix.lower() in {'.ttf','.otf','.woff','.woff2'}:
            files.update(file.parent.glob('OFL*.txt'))
    canonical={}
    referenced_pdfs=set()
    for file in sorted(files):
        if file.is_symlink() or not file.resolve().is_relative_to(docs.resolve()):
            raise p.ConfigError('Course dependency outside canonical docs: '+str(file))
        name=file.relative_to(docs).as_posix()
        if file.suffix.lower()=='.pdf' and name not in selected_pdfs:referenced_pdfs.add(name)
        else:canonical[name]=p.sha256(file)
    before=p.tree_manifest(target,True)
    retired = {name for name in before['files'] if p.paused_course_pdf(name, config)}
    if explicit and retired and not retire_course_pdfs:
        raise p.ConfigError('Retiring public course PDFs requires prepare --course-html.')
    if explicit and retired:
        untouched = set(before['files']) - set(pages)
        for name in sorted(path for path in untouched if path.endswith('.html')):
            references = p.asset_dependencies(target, before, [name])
            if references & retired:
                raise p.ConfigError('Select the public page still using a retired course PDF: '+name)
    preserved={name:item['sha256'] for name,item in before['files'].items()
               if name.lower().endswith('.pdf') and name not in selected_pdfs and name not in retired}
    pdf_hashes={name:canonical[name] for name in selected_pdfs}
    verify_files(root,pdf_hashes)
    if not referenced_pdfs<=set(preserved):
        raise p.ConfigError('New PDF requires an explicit PDF release: '+str(sorted(referenced_pdfs-set(preserved))))
    return {'mode':'built-pages' if explicit else 'course-html','pages':pages,'pdfs':pdf_hashes,'preserved_pdfs':preserved,
            'canonical_files':canonical,'render_performed':False,
            'new_content_review_performed':False,'owner_acceptance_inferred':False}


def verify_snapshot(root, seal):
    if seal.get('mode') not in {'course-html','built-pages'} or not isinstance(seal.get('pdfs'),dict):
        raise p.ConfigError('Invalid current HTML publication snapshot.')
    if seal['mode']=='course-html' and seal.get('pages')!=course_pages():
        raise p.ConfigError('Invalid course HTML inventory.')
    if seal['mode']=='built-pages' and (not seal.get('pages') or any(
            p.safe_relative(name,'existing HTML page')!=name or not name.endswith('.html') for name in seal['pages'])):
        raise p.ConfigError('Invalid selected HTML inventory.')
    verify_files(Path(root),{'docs/'+name:digest for name,digest in seal['canonical_files'].items()})
    verify_files(Path(root),seal['pdfs'])
    if any(seal['canonical_files'].get(name)!=digest for name,digest in seal['pdfs'].items()):
        raise p.ConfigError('Selected existing PDF differs between canonical and public locations.')
    if not set(seal['pages'])<=set(seal['canonical_files']):
        raise p.ConfigError('Current HTML snapshot omits a course page.')
    require_current_course_pages(Path(root).resolve(), seal["pages"])
    return seal
