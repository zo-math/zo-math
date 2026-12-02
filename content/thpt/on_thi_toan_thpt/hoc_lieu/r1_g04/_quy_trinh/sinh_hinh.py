"""Canonical graph data -> paired SVG/PDF assets through the ZO Math graph adapter."""
from pathlib import Path
import argparse, concurrent.futures, hashlib, io, json, math, os, subprocess, sys, tempfile, time
sys.path.insert(0,str(Path(__file__).resolve().parents[6]/"scripts"))
import sympy as sp
from PIL import Image, ImageDraw

PACKAGE=Path(__file__).resolve().parent.parent
ROOT=PACKAGE/"hinh"
OUTPUT=PACKAGE/"giao_dien/assets/figures_0_4"
REPO=next(p for p in ROOT.parents if (p/"scripts/zo_python.py").is_file())
EVIDENCE=PACKAGE/"_quy_trinh/ho_so"
x=sp.Symbol("x",real=True)
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def number(v):return f"{float(v):.9g}"


def replace_file(source, destination):
    for attempt in range(7):
        try:
            os.replace(source, destination)
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 1224) or attempt == 6:
                raise
            time.sleep(0.3 * (attempt + 1))


def write_text_file(path, text):
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(text.encode("utf-8"))
    temporary = Path(stream.name)
    try:
        replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def visible_line_segment(line, xmin, xmax, ymin, ymax):
    slope = line.diff(x)
    if slope == 0:
        return (xmin, xmax) if ymin <= line <= ymax else None
    crossings = sorted((level - line.subs(x, 0)) / slope for level in (ymin, ymax))
    lo, hi = max(xmin, crossings[0]), min(xmax, crossings[1])
    return (lo, hi) if lo < hi else None


def make_source(s, update_sources=False):
    f=sp.sympify(s["expr"],locals={"x":x});df=sp.diff(f,x)
    actual=[v for v in sp.solve(sp.together(df).as_numer_denom()[0],x) if v.is_real]
    actual=[v for v in actual if s["pole"] is None or v!=s["pole"]]
    if not s["domain"]:
        assert set(actual)=={sp.Integer(p[0]) for p in s["critical"]},s["id"]
    for px,py in s["critical"]:
        assert sp.simplify(f.subs(x,px)-py)==0 and df.subs(x,px)==0,s["id"]
    if s["center"]:
        cx,cy=s["center"];assert sp.simplify(f+f.subs(x,2*cx-x)-2*cy)==0
    roots=[v for v in sp.solve(sp.together(f).as_numer_denom()[0],x) if v.is_real]
    roots=[v for v in roots if s["pole"] is None or v!=s["pole"]]
    pts=[(float(v.evalf()),0) for v in roots]+s["critical"]
    if s["pole"]!=0 and not s["domain"]:pts.append((0,float(f.subs(x,0))))
    if s["domain"]:
        lo,hi=s["domain"];pts=[(lo,float(f.subs(x,lo)))]
        if hi is not None:pts.append((hi,float(f.subs(x,hi))))
        xmin,xmax=-1,(hi+2 if hi is not None else 20)
        ymin,ymax=-1,max(p[1] for p in pts)+2
    else:
        cx,cy=s["center"]
        xmin=math.floor(min([0,cx-3]+[p[0] for p in pts]))-1
        xmax=math.ceil(max([0,cx+3]+[p[0] for p in pts]))+1
        ymin=math.floor(min([0,cy-3]+[p[1] for p in pts]))-1
        ymax=math.ceil(max([0,cy+3]+[p[1] for p in pts]))+1
    from zo_graphics import lesson_layout
    layout=lesson_layout(REPO)
    xticks=set();yticks=set()
    for px,py in pts+s["critical"]+([s["center"]] if s["center"] else []):
        if abs(px-round(px))<1e-8 and px!=0:xticks.add(round(px))
        if abs(py-round(py))<1e-8 and py!=0:yticks.add(round(py))
    def tick_option(values):
        return "{"+",".join(map(str, sorted(values)))+"}" if values else r"\empty"

    shifted_x = dict(s.get("shifted_x_labels", {}))
    pole = s["pole"]
    if pole in xticks:
        shifted_x.setdefault(str(pole), [10 if pole < 0 else 7, -5])
    x_label_rise = s.get("x_label_rise", 5)
    y_label_inset = s.get("y_label_inset", 5)
    shifted_y = s.get("shifted_y_labels", {})
    x_label_anchor = "north east" if x_label_rise < 0 else "south east"
    y_label_anchor = "north east" if y_label_inset < 0 else "north west"

    def custom_ticks(axis, values, shifted):
        if not shifted:
            return []
        labels = ",".join("{}" if str(v) in shifted else "{$"+str(v)+"$}" for v in sorted(values))
        return [f"{axis}ticklabels={{{labels}}},"]
    if s["line"] and not sp.sympify(s["line"],locals={"x":x}).has(x):
        level=float(sp.sympify(s["line"]))
        if level!=0 and abs(level-round(level))<1e-8:yticks.add(round(level))
    bounds=[xmin,xmax] if s["pole"] is None else [xmin,s["pole"],xmax]
    if s["domain"]:bounds=[s["domain"][0],s["domain"][1] or xmax]
    lines=[r"\documentclass[tikz,border=3pt]{standalone}",r"\usepackage{fontspec}",
      r"\usepackage{unicode-math}",r"\usepackage{pgfplots}",r"\pgfplotsset{compat=1.18}",
      r"\usetikzlibrary{backgrounds,arrows.meta}",r"\input{zo_graph_v02.tex}",
      r"\begin{document}",r"\begin{tikzpicture}[zo graph v02 field]",r"\zoGraphVTwoLayers",
      r"\begin{axis}[zo graph v02 axis,",
      f"width={layout['frame_width_cm']}cm,height={layout['frame_height_cm']}cm,",
      f"xmin={xmin},xmax={xmax},ymin={ymin},ymax={ymax},",
      f"restrict y to domain={ymin}:{ymax},unbounded coords=jump,",
      f"xtick={tick_option(xticks)},ytick={tick_option(yticks)},",
      *custom_ticks("x", xticks, shifted_x),
      *custom_ticks("y", yticks, shifted_y),
      "xlabel={$x$},ylabel={"+("$A$" if s["domain"] else "$y$")+"},",
      r"every axis x label/.append style={at={(axis description cs:1,"+number((0-ymin)/(ymax-ymin))+r")},anchor="+x_label_anchor+",inner sep=0pt,xshift=-5pt,yshift="+str(x_label_rise)+"pt},",
      r"every axis y label/.append style={at={(axis description cs:"+number((0-xmin)/(xmax-xmin))+r",1)},anchor="+y_label_anchor+",inner sep=0pt,xshift="+str(y_label_inset)+"pt,yshift=-5pt}",
      "]",r"\node[zo graph v02 font sentinel] at (axis cs:0,0) {x};"]
    if s["pole"] is not None and s["pole"]!=0:
        lines.append(r"\addplot[zo graph v02 asymptote,forget plot] coordinates {("+f"{s['pole']},{ymin}"+") ("+f"{s['pole']},{ymax}"+")};")
    if s["line"]:
        line=sp.sympify(s["line"],locals={"x":x})
        assert all(sp.limit(f-line,x,e)==0 for e in [-sp.oo,sp.oo])
        segment = visible_line_segment(line, xmin, xmax, ymin, ymax)
        if segment is not None:
            coordinates = " ".join(f"({number(px)},{number(line.subs(x,px))})" for px in segment)
            lines.append(r"\addplot[zo graph v02 asymptote,forget plot] coordinates {"+coordinates+"};")
    guides = set()
    point_targets = {tuple(p) for p in s["critical"] + s.get("projections", [])}
    for px, py in point_targets:
        assert sp.simplify(f.subs(x, px) - py) == 0, (s["id"], px, py)
        if px and py and all(sp.sympify(v).is_integer for v in (px, py)):
            guides.update({((px, 0), (px, py)), ((0, py), (px, py))})
    if s["center"]:
        cx, cy = s["center"]
        pole = s["pole"]
        if cx and cy and all(sp.sympify(v).is_integer for v in (cx, cy)):
            if pole is None:
                assert sp.simplify(f.subs(x, cx) - cy) == 0, s["id"]
                guides.update({((cx, 0), (cx, cy)), ((0, cy), (cx, cy))})
            else:
                line = sp.sympify(s["line"], locals={"x": x})
                assert cx == pole and line.subs(x, cx) == cy, s["id"]
                # The vertical asymptote already locates the abscissa of the center.
                if line.has(x):
                    guides.add(((0, cy), (cx, cy)))
    for start, end in sorted(guides):
        coordinates = " ".join(f"({number(px)},{number(py)})" for px, py in (start, end))
        lines.append(r"\addplot[zo graph v02 auxiliary,forget plot] coordinates {"+coordinates+"};")
    for lo,hi in zip(bounds,bounds[1:]):
        eps=0.008 if s["pole"] is not None else 0
        if s["domain"]:eps=0
        lines.append(r"\addplot[zo graph v02 curve solid,domain="+f"{number(lo+eps)}:{number(hi-eps)}"+r",samples=501,forget plot] {"+s["expr"].replace("**","^")+"};")
    points=sorted({tuple(map(float,p)) for p in pts})
    if points:
        coords=" ".join("("+number(px)+","+number(py)+")" for px,py in points)
        lines.append(r"\addplot[zo graph v02 point,forget plot] coordinates {"+coords+"};")
    if s["center"]:
        cx,cy=s["center"]
        lines.append(r"\addplot[only marks,mark=x,mark size=2.3pt,draw=zoGraphVTwoText,line width=0.6pt,on layer=zoGraphVTwoMarkerLayer,forget plot] coordinates {("+f"{cx},{cy}"+")};")
    lines.append(r"\begin{pgfonlayer}{zoGraphVTwoTextLayer}")
    for mapping, values, axis in ((shifted_x, xticks, "x"), (shifted_y, yticks, "y")):
        for tick, offsets in mapping.items():
            dx, dy, *side = offsets
            assert int(tick) in values, (s["id"], tick)
            anchor = side[0] if side else ("north" if axis == "x" else "east")
            coords = f"{tick},0" if axis == "x" else f"0,{tick}"
            lines.append(r"\node[zo graph v02 tick label,inner sep=0pt,"+
                         f"anchor={anchor},xshift={dx}pt,yshift={dy}pt] at (axis cs:{coords}) "+ "{$"+tick+"$};")
    for label in s.get("asymptote_labels", []):
        px,py=label["at"]
        dx,dy=label["shift"]
        lines.append(r"\node[zo graph v02 protected label,anchor="+label["anchor"]+
                     f",xshift={dx}pt,yshift={dy}pt] at (axis cs:{px},{py}) "+"{$"+label["text"]+"$};")
    if s["center"]:
        slanted=s["pole"] is not None and s["line"] and sp.sympify(s["line"],locals={"x":x}).has(x)
        rising=s["pole"] is None and df.subs(x,cx)>0
        label_style="anchor=south east,xshift=-7pt,yshift=7pt" if slanted or rising else "anchor=south west,xshift=7pt,yshift=7pt"
        lines.append(r"\node[zo graph v02 protected label,"+label_style+"] at (axis cs:"+f"{cx},{cy}"+r") {$I$};")
    origin_styles={"below-left":"anchor=north east,xshift=-3pt,yshift=-3pt",
      "above-left":"anchor=south east,xshift=-4pt,yshift=4pt",
      "below-right":"anchor=north west,xshift=4pt,yshift=-4pt"}
    origin_style=origin_styles[s.get("origin_label","below-left")]
    lines.extend([r"\node[zo graph v02 tick label,"+origin_style+r"] at (axis cs:0,0) {$O$};",
      r"\end{pgfonlayer}",r"\end{axis}",r"\end{tikzpicture}",r"\end{document}"])
    header="% Generated from du_lieu/hinh_do_thi.json; edit data or _quy_trinh/sinh_hinh.py.\n"
    header+="% Purpose: "+s["purpose"]+"\n% Profile: ZO Math 0.4, paper; lesson-g03 physical frame, mathematical windows preserved.\n"
    source=ROOT/(s["id"]+".tex"); generated=header+"\n".join(lines)+"\n"
    if source.exists() and source.read_text("utf-8") != generated and not update_sources:
        raise ValueError("TEX differs from canonical JSON/generator; review the difference before --update-sources: "+str(source))
    write_text_file(source, generated)
    return {"id":s["id"],"source":source.name,"formula":str(f),"derivative":str(sp.factor(df)),
      "roots":[str(v) for v in roots],"critical":[[str(v),str(f.subs(x,v))] for v in actual],
      "view":[xmin,xmax,ymin,ymax],"frame_cm":[layout["frame_width_cm"],layout["frame_height_cm"]],"axis_unit_cm":[layout["frame_width_cm"]/(xmax-xmin),layout["frame_height_cm"]/(ymax-ymin)],"purpose":s["purpose"]}
def build(s, update_sources=False):
    rec=make_source(s, update_sources)
    with tempfile.TemporaryDirectory(prefix="zo_g04_official_",dir=REPO/".quarto") as tmp:
        cmd=[sys.executable,str(REPO/"scripts/zo_python.py"),"-B",str(REPO/"scripts/zo_graphics.py"),
          "graph",str(ROOT/rec["source"]),"--style","0.4","--surface","paper","--layout","lesson-g03","--check","--out-dir",tmp]
        run=subprocess.run(cmd,cwd=REPO,text=True,encoding="utf-8",errors="replace",capture_output=True)
        if run.returncode:raise RuntimeError(s["id"]+"\n"+run.stdout+run.stderr)
        for suffix in (".svg", ".pdf"):
            artifact = Path(tmp)/(s["id"]+suffix)
            destination = OUTPUT/artifact.name
            replace_file(artifact, destination)
        rec.update({"svg_sha256":H(OUTPUT/(s["id"]+".svg")),
          "pdf_sha256":H(OUTPUT/(s["id"]+".pdf")),"tool_check":"passed",
          "style":"0.4","surface":"paper","pdf_retained":True})
    print("built "+s["id"],flush=True);return rec
def previews(specs):
    images=[]
    for s in specs:
        out=subprocess.run(["rsvg-convert",str(OUTPUT/(s["id"]+".svg"))],check=True,capture_output=True)
        im=Image.open(io.BytesIO(out.stdout)).convert("RGBA")
        # Body figures use the shared paper frame; approved cover is separate.
        images.append((s["id"],im))
    for k in range(0,len(images),6):
        sheet=Image.new("RGB",(1800,1800),"white");draw=ImageDraw.Draw(sheet)
        for j,(label,im) in enumerate(images[k:k+6]):
            im.thumbnail((570,825));px=(j%3)*600+(600-im.width)//2;py=(j//3)*900+35
            sheet.paste(im,(px,py),im);draw.text(((j%3)*600+15,(j//3)*900+8),label,fill="black")
        sheet.save(EVIDENCE/f"xem_hinh_khung_g03_{k//6+1:02d}.png")
def main():
    global EVIDENCE
    parser=argparse.ArgumentParser();parser.add_argument("ids",nargs="*");parser.add_argument("--workers",type=int,default=3);parser.add_argument("--update-sources",action="store_true",help="Only after reviewing canonical JSON/generator changes and the TEX differences");parser.add_argument("--report-dir",type=Path);args=parser.parse_args()
    if args.report_dir:
        destination=args.report_dir.resolve()
        destination.relative_to(EVIDENCE.resolve())
        EVIDENCE=destination;EVIDENCE.mkdir(parents=True,exist_ok=True)
    from zo_course_math_assets import graph_inputs, canonical_digest
    inputs_before=graph_inputs(PACKAGE,REPO)
    specs=json.loads((PACKAGE/"du_lieu/hinh_do_thi.json").read_text(encoding="utf-8"))
    selected=[s for s in specs if not args.ids or s["id"] in args.ids]
    assert selected and set(args.ids)<={s["id"] for s in specs}
    previous=json.loads((PACKAGE/"giao_dien/hinh_manifest.json").read_text(encoding="utf-8"))
    if args.ids and previous.get("source_hashes")!=inputs_before:
        raise ValueError("Shared graph inputs changed; select all figures to avoid mixed provenance")

    (REPO/".quarto").mkdir(exist_ok=True)
    report=EVIDENCE/"kiem_hinh_khung_g03_20261017.json"
    prior=json.loads(report.read_text(encoding="utf-8")) if report.exists() else []
    kept=[r for r in prior if r["id"] not in {s["id"] for s in selected}]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        records=list(pool.map(lambda spec:build(spec,args.update_sources),selected))
    if graph_inputs(PACKAGE,REPO)!=inputs_before:
        raise ValueError("Graph inputs changed during generation; refuse a mixed receipt")
    write_text_file(report, json.dumps(sorted(kept+records,key=lambda r:r["id"]),ensure_ascii=False,indent=2)+"\n")
    from zo_course_math_assets import graph_inputs, canonical_digest
    manifest_path=PACKAGE/"giao_dien/hinh_manifest.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    by_id={s["id"]:s for s in specs}
    selected_ids={s["id"] for s in selected}
    for figure in manifest["figures"]:
        if figure["name"] not in selected_ids:continue
        pdf="giao_dien/assets/figures_0_4/"+figure["name"]+".pdf"
        figure.update({"input_sha256":H(PACKAGE/figure["input"]),"svg_sha256":H(PACKAGE/figure["svg"]),
                       "pdf":pdf,"pdf_sha256":H(PACKAGE/pdf),
                       "role":"lesson","style":"0.4","surface":"paper","layout":"lesson-g03",
                       "spec_sha256":canonical_digest(by_id[figure["name"]])})
    manifest["tool"]="scripts/zo_graphics.py graph --style 0.4 --surface paper --layout lesson-g03 --check"
    manifest["source_hashes"]=inputs_before
    write_text_file(manifest_path, json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    if all((OUTPUT/(s["id"]+".svg")).exists() for s in specs):previews(specs)
if __name__=="__main__":main()
