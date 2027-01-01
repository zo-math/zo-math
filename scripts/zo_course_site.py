"""Build the canonical 2027 site after successful native QMD validation.

The UI consumes only HTML just produced in this invocation. It never reads the
R01 repository, prototype inputs, audit snapshots, or a previous final HTML.
"""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit,unquote
import argparse,json,hashlib,os,re,shutil,sys
from collections import Counter
from bs4 import BeautifulSoup
from tempfile import NamedTemporaryFile
from zo_course_site_sources import context as c

ROOT=c.ROOT
CURRENT=ROOT/c.HOME/'_quy_trinh/ho_so/current_site_build.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    content = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    with NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                            dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
def relevant(raw):
    known={v.with_suffix('.qmd') for v in [*c.PAGES.values(),c.FOUNDATION]}
    result=[]
    for item in raw:
        p=Path(item);p=p.resolve().relative_to(ROOT) if p.is_absolute() else p
        if p in known:result.append(p)
    return result
def fingerprint(node):
    from copy import deepcopy
    text_node=deepcopy(node)
    for label in text_node.select('[data-r20-review-label]'):label.decompose()
    return {'text':' '.join(text_node.get_text(' ',strip=True).split()),'math':[str(m) for m in node.select('math')],'ids':[n['id'] for n in node.select('[id]')],'headings':[(n.name,n.get_text()) for n in node.select('h1,h2,h3,h4,h5,h6')],'images':len(node.select('img')),'tables':len(node.select('table')),'disclosures':[(n.get('id'),n.has_attr('open'),n.select_one('summary').get_text(' ',strip=True) if n.select_one('summary') else '') for n in node.select('details')]}
def prepare_reader(doc,key, *, scoped_view=None):
    from zo_course_review_disclosures import project_remediation, project_solutions
    from zo_course_labels import binding, guided_outline_violations
    root=doc.select_one('.reader-content')
    if root is None:raise ValueError('Native reader missing: '+key)
    source = ROOT / c.PAGES[key].with_suffix('.qmd')
    if key != 'd0':
        invalid = guided_outline_violations(json.loads(root.get('data-zo-contents', '[]')), binding(source))
        if invalid:
            raise ValueError(f'{key}: remove guided leads from contents: {", ".join(invalid)}')
    foundation_answer_owner = None
    if key in {'r1_g01', 'r1_g02', 'r1_g03', 'r1_g04'}:
        from zo_course_foundation import validate_local_answers
        from zo_course_labels import answer_action_labels
        labels = binding(source)
        foundation_answer_owner = labels.get('foundation_answer_owner')
        if foundation_answer_owner:
            for unit in labels['units']:
                if unit['function'] != 'function.foundation_confirmation':
                    continue
                answer = root.find(id=unit['answer'])
                if answer is None or answer.name != 'div' or not answer.css.match('.zo-learning-solution'):
                    continue
                title = answer.find(class_='zo-learning-summary', recursive=False)
                if title is None or title.get_text(' ', strip=True) != unit['title']:
                    raise ValueError(f'{unit["answer"]}: solution needs its canonical task title')
                title.decompose()
                summary = doc.new_tag('summary', attrs={'class': 'zo-block-title zo-learning-summary'})
                summary.string = unit['title']
                body = doc.new_tag('div', attrs={'class': 'zo-block-body'})
                body.extend(list(answer.contents))
                answer.name = 'details'
                answer['class'] += ['solution', 'zo-block', 'zo-block-gray']
                answer.extend([summary, body])
        if foundation_answer_owner or key in {'r1_g01', 'r1_g02'}:
            validate_local_answers(root, labels['units'], answer_action_labels()['forward'],
                                   answer_owner=foundation_answer_owner)
    # Also normalize valid previously-rendered native views before scoped
    # projection, so existing pages can be repaired without touching lessons.
    from zo_course_reading_regions import separate_practice_stage_headings
    separate_practice_stage_headings(root, doc)
    if key in {'r1_g05', 'r2_g01'}:
        for checkpoint in root.select('#on-lai div.zo-learning-checkpoint[data-zo-type="checkpoint"][id]'):
            region = checkpoint.parent
            task = region.parent
            if not region.css.match('.reading-region') or not task.css.match('section:is(.zo-learning-task, .level3)'):
                continue
            label = checkpoint.select_one(':scope > p:has(.zo-activity-label)')
            if label is None or checkpoint.find_next_sibling() is not None:
                raise ValueError(f'{checkpoint["id"]}: expected a trailing, labeled review checkpoint')
            # Quarto includes the trailing fenced block under the last task.
            # The existing reader presents it as a separate reading section.
            checkpoint.name = 'section'
            checkpoint['class'] = ['level4', 'r1-checkpoint']
            label['data-anchor-id'] = checkpoint['id']
            body = doc.new_tag('div', attrs={'class': 'reading-region'})
            body.extend(list(checkpoint.contents))
            checkpoint.append(body)
            preceding = task if task.css.match('.zo-learning-task') else region
            preceding.insert_after(checkpoint.extract())
    foundation = root.select_one('#on-nen:has([data-zo-foundation-layout="local-practice"])')
    if foundation is not None and key in {'r1_g01', 'r1_g02'}:
        for card in foundation.select('details.r1-foundation-unit'):
            summary = card.find('summary', recursive=False)
            if not summary:
                raise ValueError('Foundation resource has no summary')
            if not summary.find('h3', recursive=False):
                title = doc.new_tag('h3', attrs={'data-anchor-id': card['id']})
                for n in list(summary.contents):
                    title.append(n.extract())
                summary.append(title)
            for task in card.select('[data-zo-type="task"][id]'):
                if task.parent.get('class', []) == ['zo-foundation-local-exercise']:
                    continue
                frame = doc.new_tag('div', attrs={'class':'zo-foundation-local-exercise'})
                answer = task.find_next_sibling()
                if not foundation_answer_owner:
                    if not answer or not answer.css.match('details.r1-solution') or answer.get('data-zo-task') != task.get('data-zo-task'):
                        raise ValueError('Foundation task lacks its adjacent local solution: ' + task['id'])
                task.insert_before(frame)
                frame.append(task.extract())
                if not foundation_answer_owner:
                    frame.append(answer.extract())
    # Lifecycle text is replaced explicitly; no learning sentence is rewritten.
    notes=[]
    for n in root.select('.zo-pdf-current-note'):
        notes.append(n.get_text(' ',strip=True))
    if not c.pdf_downloads_paused() and root.select('#tai-tai-lieu .zo-pdf-card'):
        from zo_course_pdf_download_state import apply as apply_pdf_state
        apply_pdf_state(doc,ROOT,c.BASE/'hoc_lieu'/key)
    support = root.select_one('#tai-tai-lieu .r1-download-support')
    if support is not None:
        from zo_web_2027_downloads import project_course_support
        support.replace_with(project_course_support(support, c.OUT / c.PAGES[key], c.OUT))
    for card in root.select('#on-nen > section[data-zo-foundation="local"][data-zo-outline-group]'):
        heading = card.find('h3')
        if heading is None:
            raise ValueError('Foundation card has no source heading')
        card.name = 'details'
        card['class'] = ['zo-block', 'zo-block-gray', 'zo-learning-guidance', 'r1-foundation-unit']
        summary = doc.new_tag('summary', attrs={'class': 'zo-block-title'})
        summary.append(heading.extract())
        card.insert(0, summary)
    before=fingerprint(root)
    on_lai=root.select_one('#on-lai')
    if on_lai and not on_lai.select_one('[data-zo-review-layout="practice"]'):
        bindings=json.loads(root.get('data-r1-review-rounds','[]'))
        markers=[n for n in on_lai.select('[data-zo-context]') if str(n.get('data-zo-context','')).startswith('round:') and not n.find_parent(attrs={'data-zo-context':True})]
        if not markers and bindings:
            targets=[root.find(id=b['target']) for b in bindings]
            if any(n is None or n.parent is not on_lai for n in targets):raise ValueError('Unexpected declared review boundaries in '+key)
            for index,(first,binding) in enumerate(zip(targets,bindings)):
                stop=targets[index+1] if index+1<len(targets) else None
                group=[];node=first
                while node is not None and node is not stop:
                    group.append(node);node=node.next_sibling
                panel=doc.new_tag('details',attrs={'class':'zo-learning-guidance r01-review-round','name':'r01-review-rounds'})
                summary=doc.new_tag('summary');label=doc.new_tag('span',attrs={'data-r20-review-label':binding['view']});label.string=binding['label'];summary.append(label);panel.append(summary)
                first.insert_before(panel)
                for node in group:panel.append(node.extract())
        for outer in markers:
            if outer.select_one('details.r01-review-round'):continue
            heading=outer.find(['h3','h4'])
            if heading is None:raise ValueError('Review round lacks heading: '+key)
            prefix=[]
            for child in list(heading.parent.contents):
                prefix.append(child)
                if child is heading:break
                if getattr(child,'name',None) and 'role' not in child.get('class',[]):raise ValueError('Unexpected pre-heading content: '+key)
            panel=doc.new_tag('details',attrs={'class':'zo-learning-guidance r01-review-round','name':'r01-review-rounds'})
            summary=doc.new_tag('summary')
            for child in prefix:summary.append(child.extract())
            panel.append(summary)
            body = panel
            if outer.name == 'section' and outer.get('data-zo-review-disclosure') == 'closed':
                summary['class'] = ['zo-block-title']
                body = doc.new_tag('div', attrs={'class': 'zo-block-body'})
                panel.append(body)
            for child in list(outer.contents):body.append(child.extract())
            outer.append(panel);outer['data-zo-review-disclosure']='closed'
        panels=on_lai.select('details.r01-review-round')
        if len(panels)!=3:raise ValueError('Expected three declared independent review rounds in '+key)
        for panel in panels:panel['name']='r01-review-rounds'
    if scoped_view != "phieu-luyen":
        project_remediation(root, doc)
    project_solutions(root)
    after=fingerprint(root)
    # Grouping checkpoints changes ID traversal order only if content moved;
    # all original text, notation, headings, IDs and disclosures must survive.
    for field in ['text','math','ids','headings','images','tables']:
        if before[field]!=after[field]:raise ValueError('Review grouping changed '+field+' in '+key)
    if not all(d in after['disclosures'] for d in before['disclosures']):raise ValueError('Existing answer disclosure lost')
    if c.pdf_downloads_paused() and scoped_view is None:
        from zo_course_site_assets import PAUSED_PDF_BODY
        section = root.find(id='tai-tai-lieu')
        if section:
            section.clear()
            section.append(BeautifulSoup(PAUSED_PDF_BODY, 'html.parser').div)
    return doc,notes
def install_assets():
    import zo_share
    for path, data in zo_share.assets().items():
        dest = c.OUT / path
        if not dest.is_file() or dest.read_bytes() != data:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    from zo_course_player_assets import install as install_player_assets
    from zo_topic_art import card_art, load_registry
    (c.ASSETS/'illustrations').mkdir(parents=True,exist_ok=True)
    for key in load_registry(ROOT)['packages']:
        src,_=card_art(ROOT,key);dest=c.ASSETS/'illustrations'/(key+'.png')
        if not dest.exists() or sha(src)!=sha(dest):shutil.copyfile(src,dest)
    c.ASSETS.mkdir(parents=True,exist_ok=True)
    for name in c.SHARED_INTERFACE_ASSETS:
        dest=c.ASSETS/name
        data=c.shared_interface_asset(name)
        if not dest.exists() or dest.read_bytes()!=data:
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
    for name in ['revision-review-rounds.css','revision-review-rounds.js']:
        shutil.copyfile(ROOT/'scripts/assets'/name,c.ASSETS/name.replace('revision-',''))
    font=ROOT/'_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac/assets'
    (c.ASSETS/'fonts').mkdir(exist_ok=True)
    for name in ['BeVietnamPro_Regular.ttf','BeVietnamPro_SemiBold.ttf','STIXTwoMath.ttf','OFL_BeVietnamPro.txt','OFL_STIX.txt']:
        shutil.copyfile(font/name,c.ASSETS/'fonts'/name)
    shutil.copyfile(c.HEADER_LOGO, c.ASSETS/'logo.svg')
    shutil.copyfile(ROOT/'assets/images/qr_bao_tro_zo_math_vietcombank.jpg',c.ASSETS/'qr.jpg')
    install_player_assets(ROOT,c.OUT)
def local_check(pages, pending=None):
    pending = {path.resolve(): content for path, content in (pending or {}).items()}

    def html(path):
        content = pending.get(path.resolve())
        return content.decode('utf-8') if content is not None else path.read_text('utf-8')

    cache={}
    failures=[];references=0
    for page in pages:
        doc=BeautifulSoup(html(page),'html.parser')
        ids=[n['id'] for n in doc.select('[id]')]
        if len(ids)!=len(set(ids)):failures.append(str(page)+': duplicate IDs '+str([x for x,n in Counter(ids).items() if n>1]))
        for n in doc.select('[href],[src],[poster],[data]'):
            for attr in ['href','src','poster','data']:
                if not n.get(attr):continue
                u=urlsplit(n[attr])
                if u.scheme or u.netloc:continue
                target=(c.OUT/unquote(u.path).lstrip('/')).resolve() if u.path.startswith('/') else (page.parent/unquote(u.path)).resolve() if u.path else page
                references+=1
                if target.resolve() not in pending and not target.is_file():failures.append(f'{page.name}: missing {n[attr]}');continue
                if u.fragment and target.suffix=='.html':
                    if target not in cache:cache[target]={x['id'] for x in BeautifulSoup(html(target),'html.parser').select('[id]')}
                    if unquote(u.fragment) not in cache[target]:failures.append(f'{page.name}: missing anchor {n[attr]}')
        text=doc.get_text(' ',strip=True)
        for token in ['BẢN THẢO ĐỘC LẬP','Chờ chủ trì duyệt','Bản sửa độc lập R01','Về bản thiết kế này']:
            if token in text:failures.append(page.name+': stale prototype text '+token)
    return {'pages':len(pages),'references':references,'failures':failures}
def live_inputs():
    from zo_course_site_dependencies import build_sources
    files=build_sources(ROOT,c)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}

def freshness(record):
    failures=[]
    current=live_inputs()
    if 'page_inputs' in record:
        for page,changes in scope_state(record)[2].items():
            failures.append('Pending page: '+page+' ('+', '.join(changes)+')')
    else:
        for path in sorted(set(current)|set(record['inputs'])):
            if current.get(path)!=record['inputs'].get(path):failures.append('Changed input: '+path)
    for path,digest in record['outputs'].items():
        p=c.OUT/path
        if not p.is_file() or sha(p)!=digest:failures.append('Changed output: '+path)
    for path,digest in record.get('assets',{}).items():
        p=c.OUT/path
        if not p.is_file() or sha(p)!=digest:failures.append('Changed asset: '+path)
    return failures

def catalog_metadata():
    import yaml
    result={}
    for key,page in c.PAGES.items():
        text=(ROOT/page.with_suffix('.qmd')).read_text('utf-8')
        result[key]=yaml.safe_load(text.split('---',2)[1])
    return result

def validate_render_scope(selected):
    """Validate the requested pages; never expand a local render to the course."""
    known={v.with_suffix('.qmd') for v in [*c.PAGES.values(),c.FOUNDATION]}
    unknown=set(selected)-known
    if unknown:raise ValueError('Unknown course sources: '+str(sorted(unknown)))
    if not selected:raise ValueError('Select at least one source')

def scope_state(record):
    from zo_course_site_scope import TABLES, page_inputs, baseline, stale_pages
    inputs=live_inputs();tables=json.loads((ROOT/TABLES).read_text('utf-8'))
    current=page_inputs(ROOT,c,inputs,catalog_metadata(),tables)
    previous=baseline(ROOT,c,record,inputs,tables)
    return previous,current,stale_pages(previous,current),tables


def project_rendered(raw_paths,report=None,native_input=None,*,topics=False):
    from zo_course_site_sections import build_lock
    with build_lock(ROOT/'.quarto/course-site-sections.lock'):
        return _project_rendered(raw_paths,report,native_input,topics=topics)

def _project_rendered(raw_paths,report,native_input,*,topics=False,home_only=False,continue_on_error=False):
    selected=relevant(raw_paths)
    if not selected and not topics:return 0
    if selected:
        validate_render_scope(selected)
    from zo_course_site_sources import build as b
    c.FRESH.clear();native={};records=[]
    for source in selected:
        page=source.with_suffix('.html');text=native_input[page] if native_input is not None else (c.OUT/page).read_text('utf-8')
        if 'data-zo-course-site=' in text:raise ValueError('Expected a fresh native render, received previous final HTML')
        native[page]=text
        for key,value in c.PAGES.items():
            if value==page:c.FRESH[key]=text
    if home_only:
        if selected != [c.PAGES['home'].with_suffix('.qmd')] or topics:
            raise ValueError('Home-only build requires exactly the course Home source')
    else:
        install_assets()
    from zo_course_site_sections import declarations, full_projection
    results={}
    section_builds={}
    home_assets={}
    failures={}
    for page,text in native.items():
        print('Projecting current page:', page.as_posix(), flush=True)
        try:
            c.PAGE=page;items=c.catalog()
            sections=declarations(ROOT/page.with_suffix('.qmd'), ROOT)
            key=next((k for k,v in c.PAGES.items() if v==page),None)
            if key=='home':
                from zo_discovery_cards import image_sources, load_home_cards
                from zo_course_site_sources.home_opening import settings as home_settings

                opening_data = home_settings()
                opening_cards = load_home_cards(ROOT, opening_data['discovery_cards'])
                result = b.home(items, opening_data=opening_data, opening_cards=opening_cards)
                if home_only:
                    from zo_course_player_assets import HOME_LOADER, PLAYER
                    home_assets = {asset: ROOT / asset for asset in (HOME_LOADER, PLAYER)}
                else:
                    home_assets = image_sources(ROOT, opening_cards)
            elif key in c.KEYS:
                doc,notes=prepare_reader(BeautifulSoup(text,'html.parser'),key)
                # Compare the same approved solution-title display on both sides.
                from zo_course_answer_actions import solution_titles
                from zo_course_figure_labels import unnumber
                doc=BeautifulSoup(unnumber(solution_titles(str(doc)),key), 'html.parser')
                c.FRESH[key]=str(doc)
                item=next(p for p in items if p['id']==key)
                result,record=b.reader(item,items,sections)
                result=c.finish(result,page)
                target=BeautifulSoup(result,'html.parser').select_one('.reader-content')
                from zo_course_labels import governed, omit_reader_context_labels
                if governed(page) and omit_reader_context_labels(target):
                    if target.select_one('[data-reading-label]'):
                        raise ValueError(f'{key}: generated reader still contains context labels')
                assert fingerprint(target)==fingerprint(doc.select_one('.reader-content')),key+' native-to-r20 projection drift'
                record.update(source=str(page.with_suffix('.qmd')),source_sha256=sha(ROOT/page.with_suffix('.qmd')),lifecycle_notes_replaced=notes,review_rounds_closed=len(target.select('#on-lai details.r01-review-round:not([open])')))
            elif page==c.FOUNDATION:
                doc=BeautifulSoup(text,'html.parser');content=doc.select_one('main.content')
                if content is None:raise ValueError('Foundation native content missing')
                content.attrs.pop('id',None);content.name='article';content['class']=['reader-content']
                import yaml
                title=yaml.safe_load((ROOT/page.with_suffix('.qmd')).read_text('utf-8').split('---',2)[1])['title']
                # This independent resource keeps its own outline and native answer
                # disclosure script; it is not a segmented specialist package.
                links=[]
                for heading in content.select('h2,h3'):
                    target=heading if heading.get('id') else heading.find_parent(id=True)
                    if target is not None:
                        label=BeautifulSoup(str(heading),'html.parser')
                        for annotation in label.select('annotation'):annotation.decompose()
                        links.append('<a class="foundation-toc-'+heading.name+'" href="#'+b.esc(target['id'],quote=True)+'">'+b.esc(label.get_text(' ',strip=True))+'</a>')
                contents='<details class="foundation-contents"><summary>Trong tài nguyên này</summary><nav aria-label="Mục lục Ôn nền">'+''.join(links)+'</nav></details>'
                body=b.header('guide')+'<main id="main-content" class="utility-main"><div id="foundation-return" hidden></div><header><h1>'+b.esc(title)+'</h1></header>'+contents+str(content)+'</main>'+b.footer()
                result=b.document(doc.title.get_text().removesuffix(' – ZO Math'),body,'foundation',{'catalog':items})
                native_scripts=[n['src'] for n in doc.select('script[src]') if n['src'].endswith('giao_dien/so_gan_dung_sai_so.js')]
                if len(native_scripts)!=1:raise ValueError('Foundation canonical answer-reveal script missing or repeated')
                result=result.replace('</body>','<script src="'+b.esc(native_scripts[0],quote=True)+'" defer></script><script src="foundation-return.js" defer></script></body>')
            else:continue
            finished=c.finish(result,page)
            results[page],section_builds[page.as_posix()]=full_projection(finished,sections,c.OUT/page)
            if key in c.KEYS:records.append(record)
        except (ValueError, AssertionError) as exc:
            if not continue_on_error:
                raise
            failures[page.as_posix()]=str(exc)
            print(f"Projection failed for {page}: {exc}",flush=True)
    if failures:
        selected=[source for source in selected if source.with_suffix(".html").as_posix() not in failures]
        if not results:
            raise ValueError(f"No successful page projections: {failures}")
    include_guides = c.PAGES['home'].with_suffix('.qmd') in selected and not home_only
    if include_guides:
        c.PAGE=c.PAGES['home'];items=c.catalog()
        for name,html in [('da-luu.html',b.saved(items)),('cach-hoc.html',b.guide())]:results[c.HOME/name]=c.finish(html,c.HOME/name)
        for g in b.GUIDES:results[c.HOME/g['file']]=c.finish(b.detailed_guide(g,items),c.HOME/g['file'])
    if topics or include_guides:
        page=c.HOME/'chuyen-de.html'
        c.PAGE=page
        results[page]=c.finish(b.topics(c.catalog()),page)
    for page in results.keys()-native.keys():
        sections=declarations(ROOT/c.PAGES['home'].with_suffix('.qmd'), ROOT, output=page.name)
        results[page],section_builds[page.as_posix()]=full_projection(results[page],sections,c.OUT/page)
    home = c.PAGES['home']
    from zo_course_site_sources import nam_videos
    if not home_only and (home in results or any('data-nam-manifest=' in html for html in results.values())):
        episodes = nam_videos.load()
        for output, source in nam_videos.asset_sources(episodes).items():
            target = c.OUT / output
            if not target.is_file() or sha(target) != sha(source):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        if home in results:
            results[nam_videos.PAGE] = nam_videos.series_page()
    if home in results:
        home_images = {c.OUT / output: source.read_bytes()
                       for output, source in home_assets.items()}
        pending = {c.OUT/page: html.encode('utf-8') for page, html in results.items()}
        pending.update(home_images)
        home_check = local_check([c.OUT/home], pending)
        if home_check['failures']:
            raise ValueError('Course Home check failed: '+str(home_check['failures'][:20]))
        for output, data in home_images.items():
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
    return _finish_projection(selected, results, section_builds, records, failures, report, home_only)


def _finish_projection(selected, results, section_builds, records, failures, report, home_only):
    from zo_course_ink_assets import bind_displays
    from zo_course_site_sources.table_accessibility import project as accessible_tables
    bind_displays(c.OUT, results)
    for page, text in results.items():
        results[page] = accessible_tables(text)
    for page,text in results.items():
        dest=c.OUT/page;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(text,'utf-8',newline='\n' if home_only else None)
    # Download products come from the canonical package, independently of
    # whether Quarto's per-article resource list happens to copy each variant.
    import yaml
    for key,page in c.PAGES.items():
        if key=='home' or page.with_suffix('.qmd') not in selected:continue
        config=ROOT/page.parent/'_quy_trinh/cau_hinh_san_xuat_qmd.yml'
        variants=yaml.safe_load(config.read_text('utf-8')).get('extensions',{}).get('pdf_variants',{}) if config.is_file() else {}
        names=['index.pdf'] if key=='d0' else [v['output'] for v in variants.values()]
        for name in names:
            src=ROOT/page.parent/name;dest=c.OUT/page.parent/name
            if not src.is_file():raise ValueError('Missing canonical PDF download: '+str(src))
            if not dest.is_file() or sha(src)!=sha(dest):shutil.copyfile(src,dest)
    from zo_course_site_output import normalize_lines
    normalized_lines=[] if home_only else normalize_lines(ROOT,c.OUT,[c.OUT/p for p in results])
    from zo_course_ink_assets import project_assets
    project_assets(c.OUT, {page.as_posix() for page in results})
    check=local_check([c.OUT/p for p in results])
    # Prune only after a complete build has valid final pages. A partial
    # render must not retire assets of a page it did not regenerate.
    removed=[]
    if not check['failures'] and len(selected)==len(c.PAGES)+1:
        from zo_course_site_output import prune
        removed=prune(ROOT,c.OUT,[c.OUT/p for p in results])
    data={'built_at':datetime.now(timezone.utc).isoformat(),'root':str(ROOT),'source_mode':'fresh native QMD after existing source and render validators','sources':{p.as_posix():sha(ROOT/p) for p in selected},'outputs':{p.as_posix():sha(c.OUT/p) for p in results},'packages':records,'local_links':check,'retired_generated_assets':removed,'normalized_text_line_endings':normalized_lines,'PDF_built':False,'published':False,'owner_acceptance':False,'failed_pages':failures}
    out=Path(report).with_name(Path(report).stem+'-site.json') if report else ROOT/'_audit/course_site_build.json'
    if not out.is_absolute():out=ROOT/out
    save(out,data)
    if check['failures']:raise ValueError('Course site check failed: '+str(check['failures'][:20]))
    from zo_pdf_variant_state import refresh_current
    for source in selected:
        refresh_current(ROOT, ROOT / source)
    prior=json.loads(CURRENT.read_text('utf-8')) if CURRENT.is_file() else {}
    combined=dict(prior.get('outputs',{}),**data['outputs'])
    # All declared sources must have final HTML, never a native/intermediate page.
    complete=all((c.OUT/p).is_file() and 'data-zo-course-site=' in (c.OUT/p).read_text('utf-8') for p in [*c.PAGES.values(),c.FOUNDATION])
    record=dict(data,inputs=live_inputs(),catalog_metadata=catalog_metadata(),outputs=combined,assets={p.relative_to(c.OUT).as_posix():sha(p) for p in c.ASSETS.rglob('*') if p.is_file()},complete=complete)
    record['section_builds']={**prior.get('section_builds',{}),**section_builds}
    from zo_course_site_scope import merge_evidence, stale_pages
    previous,current,pending,tables=scope_state(prior)
    record['page_inputs']=merge_evidence(previous,current,[p.as_posix() for p in results])
    record['table_profiles']=tables
    record['pending_pages']=stale_pages(record['page_inputs'],current)
    save(CURRENT,record)
    from zo_course_site_protection import refresh
    refresh(ROOT,c,record)
    print('COURSE SITE: '+('PARTIAL' if failures else 'PASS')+'; pages='+str(len(results))+'; references='+str(check['references']))
    return int(bool(failures))
def validate_native_view_inputs(source, key, mirror, native_path):
    from zo_course_editorial import closure

    interface = ROOT / source.parent / 'giao_dien/html.json'
    inputs = [*closure(ROOT / source, ROOT), ROOT / source.parent / 'giao_dien/he_nhan.json']
    if key not in {'r1_g03', 'r1_g04', 'r1_g05'} or interface.is_file():
        inputs.append(interface)
    elif (mirror / interface.relative_to(ROOT)).exists():
        raise ValueError(f'The isolated render has an undeclared {key} HTML configuration')
    if key in {'r1_g03', 'r1_g04', 'r1_g05'}:
        package = key.removeprefix('r1_')
        inputs.extend(ROOT / name for name in (
            '_quarto.yml', '_quarto-on-thi-preview.yml',
            'scripts/zo_web_2027_production.py', f'scripts/zo_web_2027_{package}.py',
            'scripts/zo_web_2027_downloads.py',
            f'scripts/zo_{package}_revision_contract.py',
            (source.parent / '_quy_trinh/revision_r01.json').as_posix(),
        ))
    if key in {'r1_g01', 'r1_g02'}:
        # Quarto runs these package adapters inside the isolated copy, before
        # the current course site builder receives their rendered HTML.
        inputs.extend(ROOT / name for name in (
            '_quarto.yml', '_quarto-on-thi-preview.yml',
            'scripts/zo_web_2027_production.py',
            f'scripts/zo_web_2027_{key.removeprefix("r1_")}_revision.py',
            'scripts/zo_r1_g01_labels.py',
        ))
    if key == 'r1_g02':
        inputs.append(ROOT / 'scripts/zo_g02_revision_downloads.py')
    generated_at = native_path.stat().st_mtime_ns
    for path in inputs:
        relative = path.relative_to(ROOT)
        staged = mirror / relative
        if not staged.is_file() or sha(staged) != sha(path):
            raise ValueError(f'Isolated build input differs: {relative.as_posix()}. '
                             'Build again from current canonical inputs.')
        if staged.stat().st_mtime_ns > generated_at:
            raise ValueError(f'Isolated native HTML predates its input: {relative.as_posix()}. '
                             'Render this view again from current canonical inputs.')


def native_view_projection(source, view, native_input, related=()):
    """Prepare a course view from an isolated native HTML render of this source."""
    from zo_course_site_sections import Locations, declarations, project, render, replace_reader_attribute, replace_view_outline
    from zo_course_site_sources import build as b
    from zo_course_solution_prompts import project_solution_prompts

    page=source.with_suffix('.html')
    key=next((key for key, path in c.PAGES.items() if path==page), None)
    native_path=(ROOT/native_input).resolve()
    ancestors=[p for p in native_path.parents if p.name=='docs']
    if (key not in c.KEYS or view not in {'bat-dau', 'bai-hoc', 'phieu-luyen', 'tu-kiem-tra', 'on-lai', 'on-nen', 'sua-loi', 'loi-giai', 'nhat-ky', 'nguon', 'tai-tai-lieu'} or not native_path.is_relative_to(ROOT/'.quarto')
            or not ancestors or native_path.relative_to(ancestors[0])!=page):
        raise ValueError('Expected the matching view HTML from an isolated Quarto build')
    validate_native_view_inputs(source, key, ancestors[0].parent, native_path)
    raw=native_path.read_text(encoding='utf-8')
    if 'data-zo-course-site=' in raw:
        raise ValueError('Expected native HTML before course shell projection')
    doc,_=prepare_reader(BeautifulSoup(raw,'html.parser'),key,scoped_view=view)
    c.FRESH[key]=str(doc)
    c.PAGE=page
    items=c.catalog()
    item=next(p for p in items if p['id']==key)
    sections = declarations(ROOT / source, ROOT)
    result,_=b.reader(item,items,sections)
    result = c.finish(result, page)
    if view == 'sua-loi':
        intro = sections.get('cach-thuc-hien-sua-loi')
        if intro is not None:
            result = project(result, {intro.target: render(intro)}, c.OUT / page)[0]
    # R1-G05 practice, test and review imports only need the selected view and
    # its individual native answers. Do not re-project unrelated lesson sections.
    if key == 'r1_g05' and related and view not in {'phieu-luyen', 'tu-kiem-tra', 'on-lai'}:
        from zo_course_site_sections import full_projection
        result, _ = full_projection(result, sections, c.OUT / page)
    else:
        result = project_solution_prompts(result)
    fragments = {target: result[start:end]
                 for target, (start, end) in Locations(result, [view, *related]).spans.items()}
    reader = doc.select_one('.reader-content')
    update_outline = (view in {'bai-hoc', 'on-lai', 'loi-giai', 'nguon'} or
                      (key in {'r2_g02','r3_g02','r3_g03','r3_g04','r3_g05','r3_g06','r3_g07','r7_g01','r7_g02','r7_g03','r7_g04','r7_g05','r8_g01','r8_g02','r8_g03','r8_g04','r8_g05','r8_g06'} and view == 'on-nen' and reader.select_one('#on-nen [data-zo-foundation-layout]')) or
                      (view == 'sua-loi' and reader.select_one('#sua-loi [data-zo-remediation-chooser]')) or
                      (view == 'tu-kiem-tra' and reader.select_one('#tu-kiem-tra [data-zo-test-layout="paper"]')) or
                      (key in {'r1_g03', 'r1_g04', 'r2_g01'} and view in {'phieu-luyen', 'tu-kiem-tra'}) or
                      (key in {'r2_g02','r3_g02','r3_g03','r3_g04','r3_g05','r3_g06','r3_g07','r3_g08','r3_g09','r3_g10','r3_g11','r3_g12','r3_g13','r3_g14','r3_g15','r3_g16','r3_g17','r3_g18','r3_g19','r4_g01','r4_g02','r4_g03','r4_g04','r4_g05','r4_g06','r5_g01','r5_g02','r5_g03','r5_g04','r5_g05','r5_g06','r5_g07','r5_g08','r5_g09','r6_g01','r6_g02','r6_g03','r6_g04','r6_g05','r6_g06','r6_g07','r7_g01','r7_g02','r7_g03','r7_g04','r7_g05','r8_g01','r8_g02','r8_g03','r8_g04','r8_g05','r8_g06'} and view == 'phieu-luyen'))
    outline_view = {'phieu-luyen': 'luyen-tap', 'tu-kiem-tra': 'kiem-tra'}.get(view, view)
    outline = (next((entry for entry in json.loads(reader.get('data-zo-contents', '[]'))
                     if entry['view'] == outline_view), None)
               if update_outline else None)
    if view == 'sua-loi' and reader.select_one('#sua-loi > :is(#sua-chinh,[data-zo-outline-group="true"])[data-zo-review-disclosure="closed"]'):
        # A new source-owned practice group supersedes the old outline where
        # its exercises were attached to the troubleshooting table.
        from zo_course_review_disclosures import remediation_outline
        outline, _ = remediation_outline(reader)
    if view == 'on-lai' and outline is None and reader.select_one('#on-lai [data-zo-review-layout="practice"]'):
        # Older packages do not declare an Ôn lại contents entry. Derive it
        # from actual round, exercise and checkpoint owners, not title guesses.
        items = []
        for group in reader.select('#on-lai > section[data-zo-context^="round:"]'):
            heading = group.select_one(':scope > h3, :scope > .reading-region > h3')
            if not heading or not group.get('id'):
                raise ValueError('Opted-in review round lacks a title or anchor')
            children = []
            for activity in group.select(':scope > [data-zo-type="task"], :scope > [data-zo-type="checkpoint"]'):
                label = activity.select_one(':scope > h4, :scope > .reading-region > h4, .zo-activity-label')
                if not label or not activity.get('id'):
                    raise ValueError('Opted-in review activity lacks a label or anchor')
                children.append(dict(target=activity['id'], label=label.get_text(' ', strip=True)))
            if not children:
                raise ValueError('Opted-in review round lacks activities')
            items.append(dict(target=group['id'], label=heading.get_text(' ', strip=True), children=children))
        if len(items) != 3:
            raise ValueError('Expected three opted-in review rounds')
        outline = dict(view='on-lai', items=items)
    if view == 'nhat-ky' and reader.select_one('#nhat-ky h3#ghi-chi-tiet-nhat-ki'):
        items = [dict(target=h['id'], label=h.get_text(' ', strip=True))
                 for h in reader.select('#nhat-ky h3:is(#ghi-nhanh-nhat-ki, #ghi-chi-tiet-nhat-ki)')]
        if len(items) != 2:
            raise ValueError('Structured journal requires the two canonical headings')
        outline = dict(view='nhat-ky', items=items)
    if view == 'on-nen' and key in {'r1_g01', 'r1_g02'} and reader.select_one('[data-zo-foundation-layout="local-practice"]'):
        groups = []
        for card in reader.select('#on-nen details.r1-foundation-unit'):
            title = card.select_one(':scope > summary > h3')
            if not title:
                raise ValueError('Missing heading for foundation resource: ' + card['id'])
            children = []
            for task in card.select('[data-zo-type="task"][id]'):
                h = task.find('h4')
                if not h:
                    raise ValueError('Missing label for foundation task: ' + task['id'])
                children.append(dict(target=task['id'], label=h.get_text(' ', strip=True)))
            groups.append(dict(target=card['id'], label=title.get_text(' ', strip=True), children=children))
        outline = dict(view='on-nen',items=groups)
    assessment_gate = view == 'tu-kiem-tra' and reader.select_one('#tu-kiem-tra .zo-post-test-review')
    review_reader = key in {'r1_g03', 'r1_g04'} and view == 'on-lai' and 'cach-thuc-hien-on-lai' in sections
    foundation_reader = key in {'r1_g01', 'r1_g02', 'r1_g03', 'r1_g04'} and view == 'on-nen' and 'huong-dan-on-nen' in sections
    solution_reader = view == 'loi-giai' and 'cach-thuc-hien-dung-loi-giai' in sections
    download_reader = key in {'r1_g03', 'r1_g04'} and view == 'tai-tai-lieu' and 'huong-dan-tai-pdf' in sections
    practice_reader = view == 'phieu-luyen' and 'dinh-huong-luyen-tap' in sections
    outline_aliases = {'phieu-luyen': 'luyen-tap', 'tu-kiem-tra': 'kiem-tra'}
    related_views = {outline_aliases.get(area, area) for area in related}
    related_outlines = [
        entry for entry in json.loads(reader.get('data-zo-contents', '[]'))
        if entry['view'] in related_views
    ]
    scoped_rounds = 'on-lai' in [view, *related] and 'cach-thuc-hien-on-lai' in sections
    requires_runtime = bool(view == 'bat-dau' or assessment_gate or review_reader or foundation_reader
                            or solution_reader or download_reader or practice_reader or scoped_rounds)

    def project_view(selected, before):
        if selected != page:
            return before
        anchor_moves = [('fig-hinh_hop', 'phieu-luyen', 'giai-nv14')] if (
            key == 'r3_g06' and view == 'phieu-luyen' and 'giai-nv14' in related) else []
        if key == 'r3_g02' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('nen-vecto-answer', 'nen-he-answer')]
        if key == 'r4_g06' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg20', 'lg21')]
        if key == 'r5_g01' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg18', 'lg19')]
        if key == 'r5_g02' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg18', 'lg19')]
        if key == 'r5_g03' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg19', 'lg20')]
        if key == 'r5_g04' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg22', 'lg23')]
        if key == 'r5_g05' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg24', 'lg25')]
        if key == 'r5_g06' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg25', 'lg26')]
        if key == 'r5_g07' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg24', 'lg25')]
        if key == 'r5_g08' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg25', 'lg26')]
        if key == 'r5_g09' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg25', 'lg26')]
        if key in {'r6_g01', 'r6_g05'} and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg21', 'lg22')]
        if key == 'r6_g06' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg-22', 'lg-23', 'lg-24')]
        if key == 'r6_g07' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg-23', 'lg-24', 'lg-25')]
        if key == 'r7_g01' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg23', 'lg24', 'lg25', 'lg26')]
        if key in {'r7_g02', 'r7_g04'} and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg22', 'lg23', 'lg24')]
        if key == 'r8_g02' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg21', 'lg22')]
        if key == 'r8_g03' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg20', 'lg21')]
        if key == 'r8_g04' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg19', 'lg20', 'lg21', 'lg22')]
        if key == 'r8_g05' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg18', 'lg19', 'lg20', 'lg21')]
        if key == 'r8_g06' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg16', 'lg17', 'lg18', 'lg19')]
        if key == 'r8_g01' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg20', 'lg21', 'lg22')]
        if key in {'r7_g03', 'r7_g05'} and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('lg21', 'lg22', 'lg23')]
        if key == 'r6_g02' and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('giai23', 'giai24')]
        if key in {'r6_g03', 'r6_g04'} and view == 'on-nen' and 'loi-giai' in related:
            anchor_moves = [(name, 'on-nen', 'loi-giai') for name in ('giai23', 'giai24')]
        updated = project(before, fragments, c.OUT/page, anchor_moves=anchor_moves)[0]
        if view == 'bat-dau' and key == 'r1_g04':
            nav_pattern = r'<nav\b[^>]*\bclass="lesson-nav"[^>]*>.*?</nav>'
            fresh_nav = re.search(nav_pattern, result, flags=re.S)
            if fresh_nav is None:
                raise ValueError('Missing canonical lesson navigation')
            updated, nav_count = re.subn(nav_pattern, lambda _: fresh_nav[0], updated, flags=re.S)
            if nav_count != 1:
                raise ValueError('Expected one lesson navigation to refresh')
        if requires_runtime:
            shared_script = c.rel(Path('assets/course_site_2027/app.js'), page)
            updated, count = re.subn(
                r'(<script\b[^>]*\bsrc=")[^"]*/app(?:\.[0-9a-f]{16})?\.js(")',
                lambda match: match[1] + shared_script + match[2], updated)
            if count != 1:
                raise ValueError('The scoped view needs exactly one reader script binding')
        if scoped_rounds and key in {'r1_g04', 'r1_g05'}:
            updated = c.without_legacy_review_script(updated)
        for entry in ([outline] if outline else []) + related_outlines:
            updated = replace_view_outline(updated, entry)
        round_binding = 'data-r1-review-rounds'
        if view == 'on-lai' and reader.has_attr(round_binding):
            current_reader = BeautifulSoup(updated, 'html.parser').select_one('.reader-content')
            updated = replace_reader_attribute(updated, current_reader, round_binding, reader[round_binding])
        if view in {'on-lai', 'on-nen', 'sua-loi'}:
            updated = project_solution_prompts(updated, affected={view})
        return updated

    project_view.requires_runtime = requires_runtime
    return project_view

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['build','check','plan','assets']);parser.add_argument('--report');parser.add_argument('--page',action='append',default=[]);parser.add_argument('--all',action='store_true',help='Explicit full-course build')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--section',action='append',default=[],help='QMD section ID; repeat for multiple regions')
    parser.add_argument('--sync-lesson-graphs',action='store_true',help='Copy manifest-verified SVGs and update sizing in the scoped page')
    mode.add_argument('--changed-sections',action='store_true',help='Find changed declared sections and their consumers')
    mode.add_argument('--inline-emphasis', action='store_true',
                      help='Project QMD bold italic onto text-matched canonical HTML')
    native = parser.add_mutually_exclusive_group()
    native.add_argument('--native-lesson-input', type=Path, help='Import Bài học from a matching isolated native render')
    native.add_argument('--native-practice-input', type=Path, help='Import Luyện tập from a matching isolated native render')
    native.add_argument('--native-test-input', type=Path, help='Import Kiểm tra from a matching isolated native render')
    native.add_argument('--native-review-input', type=Path, help='Import Ôn lại from a matching isolated native render')
    native.add_argument('--native-foundation-input', type=Path, help='Import Ôn nền from a matching isolated native render')
    native.add_argument('--native-remediation-input', type=Path, help='Import Sửa lỗi from a matching isolated native render')
    native.add_argument('--native-solution-input', type=Path, help='Import Lời giải from a matching isolated native render')
    native.add_argument('--native-start-input', type=Path, help='Import the Bắt đầu section from a matching isolated native render')
    native.add_argument('--native-journal-input', type=Path, help='Import Nhật kí from a matching isolated native render')
    native.add_argument('--native-reference-input', type=Path, help='Import Tài liệu from a matching isolated native render')
    native.add_argument('--native-download-input', type=Path, help='Import Tải PDF from a matching isolated native render')
    parser.add_argument('--native-related', action='append', default=[], metavar='ID',
                        help='Import an additional disjoint HTML region from the same native render')
    parser.add_argument('--preserve-html-baseline', metavar='SHA256',
                        help='For a hierarchy-only native Sửa lỗi build, keep an inspected current HTML baseline')
    mode.add_argument('--reader-catalog',action='store_true',help='Refresh only the configured course switcher and its data')
    mode.add_argument('--topics-catalog',action='store_true',help='Regenerate only Chuyên đề from current catalog sources')
    mode.add_argument('--home-only', action='store_true', help='Render Home without regenerating guides, catalog, shared assets or discovery cards')
    mode.add_argument('--home-opening',action='store_true',help='Update only the Home opening on the current course site')
    mode.add_argument('--nam-videos', action='store_true', help='Build Hành trình của Nam and its current course entry points')
    mode.add_argument('--topic-titles', action='store_true', help='Synchronize topic names in the current course HTML')
    parser.add_argument('--previous-topic-title', action='append', default=[], metavar='ID=TITLE',
                        help='Previous label of an already renamed reader, for a partial title refresh')
    mode.add_argument('--course-materials', action='store_true', help='Project the approved local course-level study materials')
    mode.add_argument('--course-materials-index', action='store_true', help='Refresh only the course-level study materials index')
    mode.add_argument('--reader-nav-labels', action='store_true', help='Refresh shared navigation and full-text labels on all course reader pages')
    mode.add_argument('--pause-course-pdfs', action='store_true', help='Apply the paused PDF policy to current course HTML and its reader script')
    mode.add_argument('--search-index', action='store_true', help='Refresh the course records in the local search index')
    mode.add_argument('--figure-labels', action='store_true', help='Remove figure numbers from existing course HTML')
    mode.add_argument('--practice-stage-headings', action='store_true', help='Repair only misplaced practice stage headings on explicitly selected local readers')
    mode.add_argument('--activity-titles', action='store_true', help='Project activity names as labels on explicitly selected course readers')
    mode.add_argument('--table-accessibility', action='store_true', help='Project only accessible table names on specified readers')
    mode.add_argument('--reader-script', action='store_true', help='Refresh just the common course reader script')
    mode.add_argument('--answer-actions', action='store_true', help='Refresh solution actions in every current course reader')
    mode.add_argument('--presence-copy',action='store_true',help='Refresh only the shared QR dialog script')
    mode.add_argument('--shared-interface',action='store_true',help='Refresh the shared CSS/JS across the existing course HTML')
    mode.add_argument('--course-palette', action='store_true', help='Refresh only the 2027 course palette and stylesheet bindings')
    mode.add_argument('--reader-sidebar-covers', action='store_true', help='Add existing covers to the reader sidebar only')
    mode.add_argument('--topic-cover-images', action='store_true', help='Use the cover library on current course pages without rebuilding HTML')
    mode.add_argument('--site-header',action='store_true',help='Project the global Home link on existing course pages')
    mode.add_argument('--preserved', metavar='GIT_REV', help='Check existing HTML and sources against a Git checkpoint without certifying a native render')
    args=parser.parse_args(argv)
    if args.preserved is not None:
        if args.command != 'check' or args.page or args.all or not args.preserved:
            parser.error('Use check --preserved GIT_REV for the whole existing edition')
        from zo_course_preserved import check
        result = check(sys.modules[__name__], args.preserved)
        if args.report:
            save(ROOT/args.report, result)
        print(json.dumps(result, ensure_ascii=False))
        return int(bool(result['failures']))
    if args.site_header:
        if args.command not in ('build','plan') or args.page or args.all:
            parser.error('Use build or plan --site-header without page arguments')
        from zo_course_site_header import sync
        sync(sys.modules[__name__], args.command == 'build', args.report)
        return 0
    if args.course_palette:
        if args.command != 'assets' or args.page or args.all or args.section:
            parser.error('--course-palette requires assets without a page or section')
        from zo_course_palette_assets import refresh
        try:
            result = refresh(sys.modules[__name__], args.report or '_audit/course_palette.json')
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, str(exc) + '\n')
        print(json.dumps({**result, 'pages_updated': len(result['pages_updated'])}, ensure_ascii=False))
        return 0
    if args.nam_videos:
        if args.command != 'build' or args.page or args.all:
            parser.error('--nam-videos requires build without a page or --all')
        report = (ROOT / args.report).resolve() if args.report else None
        if report is not None and not report.is_relative_to(ROOT / '_audit'):
            parser.error('--nam-videos reports belong under _audit')
        from zo_course_site_sources.nam_videos import rebuild
        try:
            result = rebuild(sys.modules[__name__])
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, str(exc) + '\n')
        if report is not None:
            save(report, result)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.home_only and (args.command != 'build' or args.all or len(args.page or []) != 1
                           or relevant(args.page) != [c.PAGES['home'].with_suffix('.qmd')]):
        parser.error('--home-only requires build --page <Home QMD>')
    if args.home_opening:
        if args.command != 'build' or args.page or args.all:
            parser.error('--home-opening requires build without a page or --all')
        from zo_course_site_sources.home_opening import rebuild
        try:
            result = rebuild(sys.modules[__name__], args.report or '_audit/course-home-opening.json')
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, str(exc) + '\n')
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.search_index:
        if args.command != 'assets' or args.page or args.all:
            parser.error('--search-index requires assets without a page')
        from zo_course_site_assets import refresh_course_search
        try:
            refresh_course_search(sys.modules[__name__], args.report or '_audit/course_search_index.json')
        except (OSError, ValueError, RuntimeError) as exc:
            parser.exit(1, str(exc)+'\n')
        return 0
    if args.figure_labels:
        if args.command != 'assets' or args.page or args.all or args.section:
            parser.error('--figure-labels requires assets without a page or section')
        from zo_course_figure_labels import refresh
        try:
            refresh(sys.modules[__name__], args.report or '_audit/course-figure-labels.json')
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
        return 0
    if args.pause_course_pdfs:
        if args.command != 'assets' or args.page or args.all or args.section:
            parser.error('--pause-course-pdfs requires assets without a page or section')
        from zo_course_site_assets import pause_course_pdfs
        try:
            pause_course_pdfs(sys.modules[__name__], args.report or '_audit/course-pdfs-paused.json')
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc)+'\n')
        return 0
    if args.inline_emphasis:
        pages = relevant(args.page)
        if args.command not in ('plan', 'build') or args.all or not pages or len(pages) != len(args.page):
            parser.error('--inline-emphasis requires plan or build and explicit course --page paths')
        from zo_course_site_emphasis import build_emphasis
        try:
            result = build_emphasis(sys.modules[__name__], pages,
                                    args.report or '_audit/course_inline_emphasis.json',
                                    plan=args.command == 'plan')
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
        print(json.dumps({page: {**data, 'unresolved': len(data['unresolved'])}
                          for page, data in result.items()}, ensure_ascii=False))
        return int(any(data['unresolved'] for data in result.values()))
    if args.previous_topic_title and not args.topic_titles:
        parser.error('--previous-topic-title requires --topic-titles')
    native_views = {
        'bat-dau': args.native_start_input,
        'bai-hoc': args.native_lesson_input,
        'phieu-luyen': args.native_practice_input,
        'tu-kiem-tra': args.native_test_input,
        'on-lai': args.native_review_input,
        'on-nen': args.native_foundation_input,
        'sua-loi': args.native_remediation_input,
        'loi-giai': args.native_solution_input,
        'nhat-ky': args.native_journal_input,
        'nguon': args.native_reference_input,
        'tai-tai-lieu': args.native_download_input,
    }
    native_view, native_input = next(
        ((view, path) for view, path in native_views.items() if path is not None),
        (None, None),
    )
    if args.sync_lesson_graphs and (args.command != 'build' or len(args.page) != 1 or not args.section):
        parser.error('Graph sync needs one canonical page and explicit section scope')
    if args.native_related and not native_input:
        parser.error('--native-related requires a native view input')
    if args.preserve_html_baseline:
        # Keep the exact previously verified preview when the standalone R3-G02
        # build predated the course-wide scope record; only import its practice and lg12.
        practice_id = Path(args.page[0]).parent.name if len(args.page) == 1 else ''
        scoped_practice_solution = {'r3_g02': ['lg12'], 'r3_g03': ['lg08']}
        practice_r3 = (native_view == 'phieu-luyen' and practice_id in scoped_practice_solution
                       and Path(args.page[0]).as_posix().endswith(f'/hoc_lieu/{practice_id}/index.qmd')
                       and args.section == ['dinh-huong-luyen-tap']
                       and args.native_related == scoped_practice_solution[practice_id])
        remediation = native_view == 'sua-loi' and not args.native_related and args.section
        if (args.command != 'build' or len(args.page) != 1
                or not (remediation or practice_r3)
                or not re.fullmatch(r'[0-9a-f]{64}', args.preserve_html_baseline)):
            parser.error('--preserve-html-baseline requires an explicitly supported native section scope and exact SHA256')
    if args.reader_script:
        if args.command != 'assets' or args.page or args.all or native_input:
            parser.error('--reader-script requires assets without a page')
        from zo_course_site_assets import refresh_asset
        refresh_asset(sys.modules[__name__], args.report or '_audit/course_reader_script.json',
                      'app.js', lambda _: c.shared_interface_asset('app.js'))
        return 0
    if args.practice_stage_headings or args.activity_titles or args.table_accessibility:
        pages = relevant(args.page)
        if (args.command != 'build' or args.all or native_input or not pages
                or len(pages) != len(args.page) or len(set(pages)) != len(pages)):
            parser.error('Reader title repair requires explicit canonical reader pages')
        from zo_course_site_assets import refresh_practice_stage_headings
        try:
            result = refresh_practice_stage_headings(
                sys.modules[__name__], [page.with_suffix('.html') for page in pages],
                args.report or ('_audit/course_table_accessibility.json' if args.table_accessibility
                                else '_audit/course_activity_titles.json' if args.activity_titles
                                else '_audit/course_practice_stage_headings.json'),
                activity_titles=args.activity_titles, table_accessibility=args.table_accessibility)
            print(json.dumps(result, ensure_ascii=False))
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
        return 0
    if args.topic_cover_images:
        if args.command != 'assets' or args.page or args.all or native_input:
            parser.error('Topic cover refresh requires assets without a page or native input')
        from zo_course_site_assets import refresh_topic_cover_images
        try:
            refresh_topic_cover_images(sys.modules[__name__], args.report or '_audit/course_topic_cover_images.json')
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, str(exc) + '\n')
        return 0
    if args.shared_interface or args.reader_sidebar_covers:
        if args.command != 'assets' or args.page or args.all or native_input:
            parser.error('Shared interface refresh requires assets without a page or native input')
        from zo_course_site_assets import refresh_shared_interface
        try:
            default_report = '_audit/course_sidebar_covers.json' if args.reader_sidebar_covers else '_audit/course_shared_interface.json'
            refresh_shared_interface(sys.modules[__name__], args.report or default_report,
                                     sidebar_covers_only=args.reader_sidebar_covers)
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
        return 0
    if args.reader_nav_labels:
        if args.command != 'build' or args.page or args.all or native_input:
            parser.error('Reader group labels require build without a page or native input')
        from zo_course_site_assets import refresh_reader_nav_labels
        try:
            refresh_reader_nav_labels(sys.modules[__name__], args.report or '_audit/course_reader_nav_labels.json')
        except (OSError, ValueError) as exc:
            parser.exit(1,str(exc)+'\n')
        return 0
    if args.answer_actions:
        if args.command != 'assets' or args.page or args.all or native_input:
            parser.error('Answer action refresh requires assets without a page or native input')
        from zo_course_answer_actions import refresh
        try:
            refresh(sys.modules[__name__], args.report or '_audit/course_answer_actions.json')
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
        return 0
    if args.presence_copy:
        if args.command!='assets' or args.page or args.all or native_input:
            parser.error('Shared QR dialog refresh requires assets without a page or native input')
        from zo_course_site_assets import refresh_presence_copy
        refresh_presence_copy(sys.modules[__name__], args.report or '_audit/course_presence_copy.json')
        return 0
    if args.reader_catalog:
        pages=relevant(args.page)
        if args.command!='build' or args.all or len(args.page)!=1 or len(pages)!=1:
            parser.error('Reader catalog refresh requires build and exactly one canonical reader page')
        from zo_course_site_assets import refresh_reader_catalog
        print(json.dumps(refresh_reader_catalog(sys.modules[__name__],pages[0]),ensure_ascii=False))
        return 0
    if args.course_materials or args.course_materials_index:
        if args.command != 'build' or args.all or native_input or (args.course_materials_index and args.page):
            parser.error('Course materials require a scoped build. --page selects materials for --course-materials only.')
        from zo_course_site_sources.course_materials import build_index, build_materials
        operation = build_index if args.course_materials_index else build_materials
        default_report = '_audit/course_materials_index.json' if args.course_materials_index else '_audit/course_materials_build.json'
        report = (ROOT / (args.report or default_report)).resolve()
        if not report.is_relative_to(ROOT / '_audit'):
            parser.error('Course material build report must be under _audit')
        try:
            if args.page:
                record = operation(sys.modules[__name__], report, args.page)
            else:
                record = operation(sys.modules[__name__], report)
            print('COURSE MATERIALS: PASS; materials=' + str(record['materials']))
            return 0
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + '\n')
    if args.topic_titles:
        if args.command != 'build' or args.page or args.all or native_input:
            parser.error('Topic titles require a scoped build without a page or native input')
        from zo_course_topic_titles import refresh
        refresh(sys.modules[__name__], args.report or '_audit/course_topic_titles.json', args.previous_topic_title)
        return 0
    if args.topics_catalog:
        if args.command!='build' or args.page or args.all or native_input:
            parser.error('Topics catalog requires build without a page or native input')
        try:
            return project_rendered([],args.report,topics=True)
        except (OSError,ValueError) as exc:
            parser.exit(1,str(exc)+'\n')
    if native_input and (args.command!='build' or len(args.page)!=1 or not args.section):
        parser.error('A native view input needs build, one --page and explicit section fragments')
    if args.command=='assets' and args.section:
        if args.all or args.page or len(args.section)!=1:
            parser.error('A shared interface refresh needs one --section without a page')
        from zo_course_site_assets import refresh_interface_section
        try:
            refresh_interface_section(sys.modules[__name__], args.report or '_audit/course_style_section.json',
                                      args.section[0])
        except (OSError,ValueError) as exc:
            parser.exit(1,str(exc)+'\n')
        return 0
    if args.section or args.changed_sections:
        if args.all or args.command not in {'build','plan'}:
            parser.error('Section scope requires build or plan without --all')
        pages=relevant(args.page)
        if len(pages)!=len(args.page):
            parser.error('Use canonical course QMD paths')
        report=(ROOT/(args.report or '_audit/course_section_build.json')).resolve()
        if not report.is_relative_to(ROOT/'_audit'):
            parser.error('Section reports belong under _audit')
        from zo_course_site_sections import build_sections
        try:
            prepare=native_view_projection(pages[0],native_view,native_input,args.native_related) if native_input else None
            result=build_sections(pages,args.section,CURRENT,report,plan=args.command=='plan',
                                  prepare=prepare,native_view=native_view if prepare else None,
                                  preserved_baseline=(pages[0].with_suffix('.html'), args.preserve_html_baseline)
                                  if args.preserve_html_baseline else None, sync_graphs=args.sync_lesson_graphs)
        except (OSError,ValueError) as exc:
            parser.exit(1,str(exc)+'\n')
        print(json.dumps(result,ensure_ascii=False))
        return 0
    args.report=args.report or '_audit/course_site_build.json'
    if args.command=='assets':
        from zo_course_site_assets import apply
        return apply(sys.modules[__name__], args.report)
    if args.command=='plan':
        record=json.loads(CURRENT.read_text('utf-8')) if CURRENT.is_file() else {}
        pending=scope_state(record)[2]
        result={'pending_pages':pending,'automatic_full_build':False}
        save(ROOT/args.report,result);print(json.dumps(result,ensure_ascii=False));return 0
    if args.command=='check' and args.page:
        requested=relevant(args.page)
        if len(requested)!=len(args.page):raise ValueError('Use canonical QMD paths with --page')
        pages=[c.OUT/p.with_suffix('.html') for p in requested]
        record=json.loads(CURRENT.read_text('utf-8'));pending=scope_state(record)[2]
        result=local_check(pages)
        for source in requested:
            key=source.with_suffix('.html').as_posix()
            if key in pending:result['failures'].append('Pending page: '+key)
            if key not in record.get('outputs',{}) or not (c.OUT/key).is_file() or sha(c.OUT/key)!=record['outputs'][key]:
                result['failures'].append('Changed or missing output: '+key)
        result['other_pending_pages']=[p for p in pending if p not in {s.with_suffix('.html').as_posix() for s in requested}]
        save(ROOT/args.report,result);print(json.dumps(result,ensure_ascii=False));return int(bool(result['failures']))
    if args.command=='check':
        pages=[c.OUT/p for p in [*c.PAGES.values(),c.FOUNDATION]]
        from zo_course_site_sources.guidance_content import GUIDES
        pages += [c.OUT/c.HOME/n for n in ['chuyen-de.html','cach-hoc.html','da-luu.html',*[g['file'] for g in GUIDES]]]
        result=local_check(pages);record=json.loads(CURRENT.read_text('utf-8'));result['failures']+=freshness(record);result['failures']+=[] if record.get('complete') else ['Incomplete current course build'];save(ROOT/args.report,result);print(json.dumps(result,ensure_ascii=False));return int(bool(result['failures']))
    import zo_qmd
    if args.all and args.page:parser.error('Choose --page or --all, not both')
    if not args.all and not args.page:parser.error('Select --page <QMD>; use --all only for an explicitly requested full-course build')
    paths=[str(p.with_suffix('.qmd')) for p in [*c.PAGES.values(),c.FOUNDATION]] if args.all else args.page
    if len(relevant(paths))!=len(paths):parser.error('Use canonical course QMD paths')
    return zo_qmd.main(['render',*paths,'--html-only','--report',args.report] + (['--home-only'] if args.home_only else []))
if __name__=='__main__':raise SystemExit(main())
