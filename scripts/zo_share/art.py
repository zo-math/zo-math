"""Render approved 1200 x 630 layouts. Run only when artwork changes."""
import base64
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from zo_course_site_sources.course_palette import stylesheet
from zo_share import ROOT as R, COURSE, TOPIC, selection, ART, INDEX

B=R.parent/'zo_math_tai_nguyen/zo_brand/thot_trac'
O=R/'assets'
L=R/'_design/bieu-tuong-thot-trac/ZO-Math.svg'
F=O/'fonts'
palette=dict(re.findall(r'--zo-(\w+): (#[0-9A-F]+)',stylesheet(R).decode().split('}')[0]))
ink,red,white=[palette[k] for k in ('g900','r600','g000')]
fonts=[TTFont(f) for f in [F/'STIXTwoText-Semibold.otf',F/'STIXTwoText-Italic.otf',R/'_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac/assets/BeVietnamPro_SemiBold.ttf']]
def txt(t,x,y,size,i=0,color=ink,center=False):
 f=fonts[i];glyphs=f.getGlyphSet();k=size/f['head'].unitsPerEm;off=0;parts=[]
 for c in t:
  g=glyphs[f.getBestCmap()[ord(c)]];pen=SVGPathPen(glyphs);g.draw(pen)
  if pen.getCommands():parts.append(f'<path transform="translate({off})" d="{pen.getCommands()}"/>')
  off+=g.width
 return f'<g fill="{color}" transform="translate({x-(off*k/2 if center else 0)} {y}) scale({k} {-k})">'+''.join(parts)+'</g>'
def img(p,x,y,w,h,fit='meet'):
 assert p.is_file(),p
 href='data:'+('image/png' if p.suffix=='.png' else 'image/svg+xml')+';base64,'+base64.b64encode(p.read_bytes()).decode()
 if p.suffix=='.webp':
  raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-f','image2pipe','-vcodec','png','-'])
  href='data:image/png;base64,'+base64.b64encode(raw).decode()
 return f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid {fit}" xlink:href="{href}"/>'
def logo(x,y):
 return img(L,x,y,102,102)+txt('ZO Math',x+114,y+70,56)

def layout(key,pic):
 art=logo(428,28)
 if key=='home':
  art=img(pic,0,50,1200,800)+logo(428,24)+txt('Học trong kỉ nguyên trí tuệ nhân tạo,',600,177,37,1,ink,True)+txt('học để tìm lại chính mình.',600,235,46,1,red,True)
 elif key=='course':
  fade='<defs><linearGradient id="wash" x2="0" y2="1"><stop offset="0" stop-color="white"/><stop offset="0.46" stop-color="white" stop-opacity=".96"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient></defs><rect width="1200" height="355" fill="url(#wash)"/>'
  art=img(pic,0,63,1200,675)
  art=art+fade+logo(428,22)+txt('Ôn toán',353,222,83)+txt('2027',672,222,83,0,red)
 elif key=='about':
  art=img(pic,400,45,400,400)+txt('ZO Math',600,550,104,0,ink,True)
 else:
  art+=img(pic,260,132,680,384)
  art+=txt('Kiến tạo' if key.startswith('essay') else 'Ôn toán 2027',600,579,38,2,red,True)
 svg=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1200" height="630"><rect width="1200" height="630" fill="{white}"/>{art}</svg>'
 return svg

def sources():
    yield 'home', B/'bia-mang-xa-hoi/Hanh-trinh.png'
    yield 'about', L
    yield 'course', R/COURSE/'assets/illustrations/home-opening/v2/cong.webp'
    for name in sorted(selection()):
        if name.startswith(TOPIC) and re.fullmatch(r'r\d+_g\d+/index.html',name[len(TOPIC):]):
            code=Path(name).parent.name
            yield code, R/'docs/assets/course_site_2027/sidebar-covers'/(code+'.svg')
        elif name.startswith('content/kien_tao/') and Path(name).stem in ('diu_dang_va_gai_goc','tien_thoai_nhip_nhang'):
            first=Path(name).stem=='diu_dang_va_gai_goc'
            figure='thap_he_so_nhi_thuc_den_n_bang_9' if first else 'cac_moc_luy_thua_cua_2'
            yield 'essay' if first else 'essay2', (R/name).parent/'figures'/figure/(figure+'.svg')


def render():
    with tempfile.TemporaryDirectory(dir=R/'_audit') as folder:
        tmp=Path(folder)
        for key,src in sources():
            (tmp/(key+'.svg')).write_text(layout(key,src),encoding='utf8')
        subprocess.run(['inkscape.com','--export-type=png',*sorted(tmp.glob('*.svg'))],check=True)
        result={}
        ART.mkdir(parents=True,exist_ok=True)
        for key,_ in sources():
            data=(tmp/(key+'.png')).read_bytes()
            name=key+'-'+hashlib.sha256(data).hexdigest()[:10]+'.png'
            (ART/name).write_bytes(data)
            result[key]=name
        INDEX.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf8')
