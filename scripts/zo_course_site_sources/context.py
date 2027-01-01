"""Live canonical inputs and portable routes for the 2027 course UI."""
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, unquote
from datetime import datetime
import os,json,hashlib,shutil,re,sys
import yaml
from bs4 import BeautifulSoup
from . import course_palette

ROOT=Path(__file__).resolve().parents[2]
BASE=Path('content/thpt/on_thi_toan_thpt')
HOME=BASE/'tot_nghiep_thpt/2027'
PRACTICE_TITLE = 'Luyện tổng hợp và thi thử'
DATA=ROOT/HOME/'_data/chuong_trinh.yml'
DESIGN=Path(__file__).resolve().parent
OUT=ROOT/'docs'
ASSETS=OUT/'assets/course_site_2027'
TEA_ICON = ROOT / 'assets/images/zo-math-tra-sua/zo-math-tra-sua.svg'
HEADER_LOGO = (ROOT / '_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac'
               / 'logos_thu_nghiem/trong-suot/do/horizontal.svg')
HTML_MATH_FONT = 'fonts/ZOMathRadical.ttf'
HTML_MATH_FONT_SHA256 = '91e2e857cc6e711a2dde6943655642c6cd63aff395e18fcfde80f4d533a57909'
SHARED_INTERFACE_ASSETS = (
    HTML_MATH_FONT,
    'zo-colors.css', *course_palette.LEGACY,
    'site.css', 'course-redesign.css', 'learning-redesign.css', 'guidance.css',
    'learning-format.css', 'app.js', 'presence.js', 'foundation-return.js',
    'answer-actions.css', 'answer-actions.js',
)
KEYS=['d0','r1_g01','r1_g02','r1_g03','r1_g04','r1_g05','r2_g01','r2_g02',
      'r3_g01','r3_g02','r3_g03','r3_g04','r3_g05','r3_g06','r3_g07','r3_g08','r3_g09','r3_g10','r3_g11','r3_g12','r3_g13','r3_g14','r3_g15','r3_g16','r3_g17','r3_g18','r3_g19','r4_g01','r4_g02','r4_g03','r4_g04','r4_g05','r4_g06','r5_g01','r5_g02','r5_g03','r5_g04','r5_g05','r5_g06','r5_g07','r5_g08','r5_g09','r6_g01','r6_g02','r6_g03','r6_g04','r6_g05','r6_g06','r6_g07','r7_g01','r7_g02','r7_g03','r7_g04','r7_g05','r8_g01','r8_g02','r8_g03','r8_g04','r8_g05','r8_g06']
PAGES={key:BASE/'hoc_lieu'/key/'index.html' for key in KEYS}
PAGES['home']=HOME/'index.html'
FOUNDATION=BASE/'hoc_lieu/_dung_chung/nen/so_gan_dung_sai_so.html'
FRESH={}
PAGE=PAGES['home']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rel(path,page=None):return os.path.relpath(OUT/path,(OUT/(page or PAGE)).parent).replace('\\','/')
def fresh(key):
    if key not in FRESH:raise ValueError('Fresh successful QMD render required: '+key)
    return BeautifulSoup(FRESH[key],'html.parser')
def native_ref(value,page):
    url = urlsplit(value)
    if url.scheme or url.netloc or not url.path.endswith('.qmd'):
        return value
    # A one-page Quarto project leaves links to other QMDs unresolved.
    path = unquote(url.path)
    target = (OUT/path.lstrip('/') if path.startswith('/') else (OUT/page).parent/path).resolve()
    if not target.is_relative_to(OUT):
        return value
    output = target.relative_to(OUT).with_suffix('.html')
    if output not in PAGES.values() and output != FOUNDATION:
        return value
    return urlunsplit(('', '', url.path.removesuffix('.qmd')+'.html', url.query, url.fragment))
def catalog(*, write_assets=True):
    from zo_course_cover import load_cover, website_cover_file, website_library
    from zo_course_ink_assets import BINDINGS, displayed_cover
    bindings = json.loads((ROOT/BINDINGS).read_bytes()) if (ROOT/BINDINGS).exists() else {}
    config=yaml.safe_load(DATA.read_text('utf-8'))
    library=website_library(ROOT)
    if library and set(library)!=set(config['program']['local_topic_catalog']):
        raise ValueError('Website cover library must match the topic catalog')
    refs={r['id']:r for r in config['packages']}
    if set(KEYS)-set(refs):raise ValueError('Course catalog missing a current package')
    items=[]
    for key in KEYS:
        folder=ROOT/BASE/'hoc_lieu'/key
        meta=yaml.safe_load((folder/'index.qmd').read_text('utf-8').split('---',2)[1])
        image=load_cover(ROOT,key,allow_direction_approved=key in {'r1_g05','r2_g01','r3_g07'})
        cover=json.loads((folder/'giao_dien/anh_bia.json').read_text('utf-8'))
        if key in library:
            image=website_cover_file(ROOT,key,'16x9',image.suffix,library)
            cover={'alt':library[key]['alt']}
        dest=ASSETS/'covers'/(key+image.suffix)
        if not dest.exists() or sha(dest)!=sha(image):
            if not write_assets:
                raise ValueError('Catalog cover differs from its source: '+key)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(image,dest)
        item=dict(id=key,code=key.replace('_','-').upper(),title=meta['title'],summary=refs[key]['summary'],group='D0' if key=='d0' else key[:2].upper(),url=rel(PAGES[key]),cover=rel(dest.relative_to(OUT)),coverAlt=cover.get('alt',meta['title']),has_pdf=bool(meta.get('r1-download-files') or meta.get('r1-section-download-files')))
        if library.get(key, {}).get('sidebar_export'):
            source = website_cover_file(ROOT, key, 'sidebar', '.svg', library)
            sidebar = ASSETS / 'sidebar-covers' / f'{key}.svg'
            expected = displayed_cover(OUT, sidebar, source.read_bytes(), bindings, build=write_assets)
            if not sidebar.exists() or sidebar.read_bytes() != expected:
                if not write_assets:
                    raise ValueError('Catalog sidebar cover differs from its source: '+key)
                sidebar.parent.mkdir(parents=True, exist_ok=True)
                sidebar.write_bytes(expected)
            item['sidebar_cover'] = rel(sidebar.relative_to(OUT))
        items.append(item)
    return items
def presence_support_copy():
    from zo_home_qmd import read_support_copy

    title, invitation, _ = read_support_copy((ROOT/HOME/'index.qmd').read_text('utf-8'))
    return dict(title=title, invitation=invitation)


def appearance_swatches():
    choices = (('gray-1', 'Trắng ấm'), ('gray-7', 'Xám'))
    return ''.join(
        f'<label class="theme-choice"><input type="radio" name="canvas" value="{key}"'
        f' aria-label="{label}"{" checked" if key == "gray-1" else ""}>'
        f'<span class="theme-color" style="--swatch:var(--zo-{key})"></span><span>{label}</span></label>'
        for key, label in choices
    )


def presence_script():
    source = (DESIGN/'presence.js').read_text('utf-8')
    marker = '/* canonical support copy */ null'
    if source.count(marker) != 1:
        raise ValueError('Expected one placeholder for the canonical support copy')
    home = (ROOT/HOME/'index.qmd').read_text('utf-8')
    thought = re.search(r'^\[\*([^*\n]+)\*\]\{\.brand-thought \.home-paragraph\}$', home, re.M)
    if not thought:
        raise ValueError('Home QMD requires the canonical brand thought')
    lead = re.search(r'^\[([^\n]*)\]\{\.home-lead \.home-paragraph\}$', home, re.M)
    lead_parts = lead[1].split('**') if lead else []
    if len(lead_parts) != 3:
        raise ValueError('Home QMD requires the introduction with one bold phrase')
    copy = dict(presence_support_copy(), brand_thought=thought[1],
                course_title=yaml.safe_load(DATA.read_text('utf-8'))['program']['title'],
                home_lead=lead_parts, appearance_swatches=appearance_swatches(),
                tea_icon=TEA_ICON.read_text('utf-8').strip())
    return source.replace(marker, json.dumps(copy, ensure_ascii=False)).encode('utf-8')


def presence_data():
    cfg=yaml.safe_load(DATA.read_text('utf-8'))['program']['exam_countdown']
    doc=BeautifulSoup((ROOT/'_design/web_2027_mau_dung_chung/templates/support.html.tpl').read_text('utf-8'),'html.parser')
    fields={d.get_text(' ',strip=True):d.find_next_sibling('dd').get_text(' ',strip=True) for d in doc.select('dt')}
    target=cfg['target']
    return dict(target=target,status=cfg['status'],date=datetime.fromisoformat(target).strftime('%H:%M · %d/%m/%Y'),notice='Ngày thi năm 2027 chưa được xác nhận; mốc này dùng để tham khảo khi lập kế hoạch ôn tập.',source=cfg['source_url'],qr=rel(Path('assets/course_site_2027/qr.jpg')),**presence_support_copy(),bank=fields['Ngân hàng'],account=fields['Số tài khoản'],owner=fields['Chủ tài khoản'],memo=fields['Nội dung chuyển khoản'])

def pdf_downloads_paused():
    return yaml.safe_load((ROOT / 'publish_public.yml').read_text(encoding='utf-8')).get('course_pdfs_paused', False)


def shared_interface_asset(name):
    if name == 'zo-colors.css':
        return course_palette.stylesheet(ROOT)
    if name in course_palette.LEGACY:
        return course_palette.kit_stylesheet(name, ROOT / course_palette.LEGACY[name])
    if name == 'presence.js':
        return presence_script()
    data = (DESIGN / name).read_bytes()
    if name == 'learning-format.css':
        from zo_course_site_sections import section_style

        tables = ROOT / '_design/web_2027_mau_dung_chung/course-tables.css'
        # Keep the tooltip section last, as in the existing course output.
        tooltip = section_style(data, 'course-tooltip-colors')
        if tooltip:
            data = data.replace(tooltip, b'', 1)
        data += b'\n' + course_palette.kit_stylesheet('course-tables.css', tables)
        if tooltip:
            data += b'\n' + tooltip + b'\n'
    if name == 'app.js':
        from .build import READER_NAV_ICONS, icon

        marker = b'/* canonical course icons */ {}'
        if data.count(marker) != 1:
            raise ValueError('Expected one placeholder for course icons')
        icons = {'pdfDownload': icon(READER_NAV_ICONS['tai-tai-lieu'])}
        data = data.replace(marker, json.dumps(icons).encode('utf-8'))
        data = data.replace(b'/* course PDF policy */ false',
                            b'true' if pdf_downloads_paused() else b'false')
    if name == HTML_MATH_FONT:
        if hashlib.sha256(data).hexdigest() != HTML_MATH_FONT_SHA256:
            raise ValueError('The shared HTML math font does not match the approved font')
        return data
    if name == 'site.css':
        faces = re.findall(rb'@font-face\s*\{([^{}]*)\}', data)
        math_faces = [face for face in faces
                      if re.search(rb'\bfont-family\s*:\s*ZOMath\s*;', face)]
        if len(math_faces) != 1 or not re.search(
            rb'''\bsrc\s*:\s*url\(\s*['"]?''' + re.escape(HTML_MATH_FONT.encode())
            + rb'''['"]?\s*\)\s*;''', math_faces[0]
        ):
            raise ValueError('The shared stylesheet must bind ZOMath to the approved HTML font')
    return data.replace(b'\r\n', b'\n')

def limit_reader_catalog(text,page):
    config=ROOT/page.parent/'giao_dien/html.json'
    settings=json.loads(config.read_text('utf-8')) if config.is_file() else {}
    keys=settings.get('reader_catalog')
    if keys is None:return text
    show_pending=settings.get('reader_catalog_show_pending') is True
    owner=next((key for key, path in PAGES.items() if path==page),None)
    if not isinstance(keys,list) or owner not in keys or len(keys)!=len(set(keys)) or not set(keys)<=set(KEYS):
        raise ValueError(f'Invalid public reader catalog for {page}')
    menu=(r'<details class="course-switcher">.*?</details>|'
          r'<dialog\b[^>]*\bid="course-switcher"[^>]*>.*?</dialog>')
    data=r'(<script id="page-data" type="application/json">)(.*?)(</script>)'
    def trim_menu(match):
        def render_item(link):
            key, label = link.groups()
            if key in keys:
                return link[0]
            if show_pending:
                label = label.removesuffix(' <small>Chưa phát hành</small>')
                return f'<a data-course-page="{key}" aria-disabled="true">{label} <small>Chưa phát hành</small></a>'
            return ''
        trimmed = re.sub(r'<a\b[^>]*data-course-page="([^"]+)"[^>]*>(.*?)</a>', render_item, match[0], flags=re.S)
        return re.sub(r'<section\b[^>]*class="course-switcher-strand"[^>]*>\s*<h3\b[^>]*>[^<]*</h3>\s*</section>', '', trimmed)
    def trim_data(match):
        payload=json.loads(match[2]);items=payload['catalog']
        if set(keys)-{item['id'] for item in items}:
            raise ValueError(f'Missing entries in the reader catalog for {page}')
        payload['catalog']=[item for item in items if item['id'] in keys]
        return match[1]+json.dumps(payload,ensure_ascii=False).replace('</','<\\/')+match[3]
    text,menus=re.subn(menu,trim_menu,text,flags=re.S)
    text,blocks=re.subn(data,trim_data,text,flags=re.S)
    if (menus,blocks)!=(1,1):raise ValueError(f'Expected one reader catalog for {page}')
    return text

def without_legacy_review_script(text):
    return re.sub(r'<script\b[^>]*\bsrc="(?:[^"]*/)?review-rounds\.js"[^>]*>\s*</script>', '', text)


def sync_favicon(doc, page):
    """Keep one portable icon link when replacing the native Quarto head."""
    href = rel(Path('images/favicon.ico'), page)
    icons = doc.head.select('link[rel~="icon"]')
    if len(icons) == 1 and icons[0].get('href') == href:
        return False
    for icon in icons:
        icon.decompose()
    doc.head.append(doc.new_tag('link', rel='icon', href=href))
    return True


def finish(text,page):
    if page in {PAGES['r1_g04'], PAGES['r1_g05']} and 'id="cach-thuc-hien-on-lai"' in text:
        text=without_legacy_review_script(text)
    doc=BeautifulSoup(text,'html.parser')
    routes={'/index.html':Path('index.html'),'index.html':PAGES['home'],**{k+'.html':PAGES[k] for k in KEYS}}
    for name in ['chuyen-de.html','cach-hoc.html','da-luu.html','cach-hoc-bai-hoc.html','cach-hoc-luyen-tap.html','cach-hoc-kiem-tra.html','cach-hoc-on-lai.html']:
        routes[name]=HOME/name
    from .guidance_content import GUIDES
    for guide in GUIDES:routes[guide['file']]=HOME/guide['file']
    # Quarto expands links differently in single-page and multi-page renders.
    # Keep the same canonical entry metadata in either build.
    if page in (PAGES['home'], PAGES['d0']):
        other = PAGES['d0'] if page == PAGES['home'] else PAGES['home']
        for link in doc.select('a[data-canonical-href]'):
            u = urlsplit(link['data-canonical-href'])
            if u.scheme or u.netloc or not u.path:
                continue
            path = (OUT / page.parent / unquote(u.path)).resolve()
            if path in (OUT / other, OUT / other.with_suffix('.qmd')):
                link['data-canonical-href'] = urlunsplit(u._replace(path=rel(other, page)))
    for n in doc.select('[href],[src]'):
        # Native learning URLs are already relative to this very same location.
        if n.find_parent(class_='reader-content'):continue
        for attr in ['href','src']:
            value=n.get(attr)
            if not value:continue
            u=urlsplit(value)
            if u.scheme or u.netloc or not u.path:continue
            dest=routes.get(unquote(u.path))
            if u.path in ['site.css','course-redesign.css','learning-redesign.css','guidance.css','learning-format.css','zo-colors.css','app.js','presence.js','review-rounds.js','review-rounds.css','foundation-return.js','logo.svg']:
                dest=Path('assets/course_site_2027')/u.path
            legacy = course_palette.legacy_name(u.path) if n.name == 'link' else None
            if legacy:
                dest = Path('assets/course_site_2027') / legacy
            if dest is not None:n[attr]=rel(dest,page)+('?' +u.query if u.query else '')+('#'+u.fragment if u.fragment else '')
    doc.body['data-zo-course-site']='r20-integrated-v1'
    sync_favicon(doc, page)
    # The course projection replaces Quarto's shell, including its shared footer.
    # Reuse the same analytics source and keep finish() safe to call twice.
    if doc.find(id='zo-web-analytics') is None:
        analytics=BeautifulSoup((ROOT/'assets/html/web-analytics.html').read_text('utf-8'),'html.parser')
        for node in list(analytics.contents):doc.body.append(node.extract())
    from zo_course_answer_actions import bind
    from zo_course_figure_labels import unnumber
    text = limit_reader_catalog(unnumber(str(doc), page.parent.name), page)
    context = sys.modules[__name__]
    from .nam_videos import project_page
    from .table_accessibility import project as accessible_tables
    import zo_share
    return zo_share.project(accessible_tables(project_page(bind(text, page, context), page)), page)
