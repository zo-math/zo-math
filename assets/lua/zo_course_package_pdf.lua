local print_dir=pandoc.path.directory(debug.getinfo(1,"S").source:gsub("^@", ""))
-- Source-owned PDF projection for native QMD packages using the shared course shell.
local print = assert(loadfile(pandoc.path.join({print_dir, 'zo_course_print.lua'})))()
local latex = FORMAT:match('latex') ~= nil
local canonical, variant
local layout=nil
local section_views={ ["bat-dau"]="bat-dau",["bai-hoc"]="bai-hoc",["phieu-luyen"]="luyen-tap",["tu-kiem-tra"]="kiem-tra",["on-lai"]="on-lai",["on-nen"]="on-nen",["sua-loi"]="sua-loi",["nhat-ky"]="nhat-ki",["loi-giai"]="loi-giai" }
local function str(v) return pandoc.utils.stringify(v or '') end
local function raw_title(s)
  local title=s:match('<summary[^>]*>(.-)</summary>')
  return title and pandoc.read(title,'html').blocks or nil
end
local function normalize(blocks)
  local out=pandoc.Blocks{}; local stack={}; local current=out
  for _,b in ipairs(blocks) do
    if b.t=='RawBlock' and b.format=='html' then
      local s=b.text
      if s:match('^%s*<p%s[^>]*zo%-source%-note') then
        if s:match('</p>%s*$') then current:insert(pandoc.Div(pandoc.read(s,'html').blocks,pandoc.Attr(s:match('id="([^"]+)"') or '',{'zo-source-note'})))
        else local frame={parent=current,body=pandoc.Blocks{},kind='source-note',id=s:match('id="([^"]+)"') or ''};stack[#stack+1]=frame;current=frame.body end
      elseif s:match('^%s*</p>') and #stack>0 and stack[#stack].kind=='source-note' then
        local frame=table.remove(stack);local note=pandoc.Div(current,pandoc.Attr(frame.id,{'zo-source-note'}));current=frame.parent;current:insert(note)
      elseif s:match('^%s*<figure[%s>]') then
        local frame={parent=current,body=pandoc.Blocks{},title=pandoc.Blocks{},kind='figure',
          id=s:match('id="([^"]+)"') or '',panels=s:find('zo%-graph%-pair')}
        stack[#stack+1]=frame;current=frame.body
      elseif s:match('^%s*<figcaption[%s>]') then
        assert(#stack>0 and stack[#stack].kind=='figure','Caption without figure');stack[#stack].pending=true
      elseif s:match('^%s*</figcaption>') then
        stack[#stack].pending=false
      elseif s:match('^%s*</figure>') then
        local frame=assert(table.remove(stack),'Figure without opening');assert(frame.kind=='figure')
        local content=pandoc.Blocks{}
        for _,child in ipairs(current) do
          if child.t=='Figure' then content:extend(child.content) else content:insert(child) end
        end
        local fig=pandoc.Figure(content,pandoc.Caption(frame.title),pandoc.Attr(frame.id))
        fig.attributes['zo-explicit-caption']='true'
        if frame.panels then fig.attributes['zo-keep-panels']='true' end
        current=frame.parent;current:insert(fig)
      elseif s:match('^%s*<details[%s>]') then
        local id=s:match('id="([^"]+)"') or ''
        local guidance=s:find('zo%-learning%-guidance') or s:find('r1%-foundation%-unit')
        local frame={parent=current,body=pandoc.Blocks{},title=pandoc.Blocks{},id=id,guidance=guidance}
        stack[#stack+1]=frame;current=frame.body
        local title=raw_title(s);if title then frame.title=title end
      elseif s:match('^%s*</details>') then
        local frame=assert(table.remove(stack),'Unbalanced PDF details')
        local body=print.box_body(current)
        local box=pandoc.Div({pandoc.Div(frame.title,pandoc.Attr('',{'zo-block-title'})),pandoc.Div(body,pandoc.Attr('',{'zo-block-body'}))},pandoc.Attr(frame.id,{'zo-block',frame.guidance and 'zo-block-white' or 'zo-block-gray'}))
        current=frame.parent;current:insert(box)
      elseif s:match('^%s*<summary') then
        assert(#stack>0,'Summary without details');local title=raw_title(s);if title then stack[#stack].title=title else stack[#stack].pending=true end
      elseif s:match('^%s*</summary') then
        if #stack>0 then stack[#stack].pending=false end
      elseif s:match('^%s*<a id=') then
        current:insert(pandoc.Div({},pandoc.Attr(assert(s:match('id="([^"]+)"')))))
      elseif s:match('^%s*<figure') or s:match('^%s*</figure') or s:match('^%s*</?figcaption') or s:find('lesson%-toc') then
        -- Presentation-only HTML wrappers have no learner content.
      else current:insert(b) end
    elseif #stack>0 and stack[#stack].pending then
      stack[#stack].title:insert(b)
    elseif b.t=='Div' then
      b.content=normalize(b.content)
      if b.classes:includes('r1-figure') then
        local figure,caption=nil,nil
        for _,child in ipairs(b.content) do
          if child.t=='Figure' then figure=child end
          if child.t=='Div' and child.classes:includes('r1-figcaption') then caption=child end
        end
        if figure and caption then
          figure.caption.long=caption.content
          figure.attributes['zo-explicit-caption']='true'
          local kept=pandoc.Blocks{}
          for _,child in ipairs(b.content) do
            if not (child.t=='Div' and child.classes:includes('r1-figcaption')) then kept:insert(child) end
          end
          b.content=kept
        end
      end
      current:insert(b)
    else current:insert(b) end
  end
  assert(#stack==0,'Unclosed PDF details')
  return out
end
local function ids(doc)
  local result={}
  local function keep(n) if n.identifier and n.identifier~='' then result[n.identifier]=true end end
  doc:walk({Header=keep,Div=keep,Span=keep,Table=keep,Image=keep})
  return result
end
local function visible_math(doc)
  -- An image alt string can be duplicated in Pandoc's implicit Figure caption.
  -- When the source provides a separate caption, only that caption is visible.
  local copy=doc:walk({Div=function(div)
    if div.classes:includes('r1-figure') then
      local explicit=false
      for _,child in ipairs(div.content) do
        if child.t=='Div' and child.classes:includes('r1-figcaption') then explicit=true end
      end
      if explicit then
        div.content=pandoc.Pandoc(div.content):walk({Figure=function(fig)
          if fig.attributes['zo-explicit-caption']~='true' then fig.caption.long=pandoc.Blocks{} end
          return fig
        end}).blocks
      end
    end
    return div
  end,Image=function(image) image.caption=pandoc.Inlines{};return image end})
  local values={};copy:walk({Math=function(m) values[#values+1]=m.text end})
  return table.concat(values,'\0')
end
local function prepare(doc)
  if not latex or #doc.blocks==0 then return nil end
  assert(doc.meta['zo-course-pdf-shell'],'Build through zo_pdf.py with shared shell')
  variant=str(doc.meta['zo-pdf-variant']);canonical=str(doc.meta['zo-pdf-branding']['canonical-url'])
  if doc.meta['zo-course-print-v2'] then
    local file=assert(io.open(pandoc.path.join({print_dir,'../tex/zo-course-print-runtime.json'}),'r'))
    layout=pandoc.json.decode(file:read('*a'));file:close()
  end
  if variant=='student' or variant=='kiem_tra' then
    doc=doc:walk({Div=function(d)
      if d.classes:includes('zo-post-test-review') then return {} end
    end,Span=function(s)
      if s.classes:includes('zo-post-test-review-reference') then return {} end
    end})
  end
  local root=nil
  for _,b in ipairs(doc.blocks) do if b.t=='Div' and b.classes:includes('zo-on-thi-package') then root=b end end
  assert(root,'Missing canonical package root')
  local before=visible_math(doc)
  doc.blocks=normalize(root.content)
  local after=visible_math(doc)
  assert(before==after,'PDF normalization changed visible mathematics')
  doc=doc:walk({RawInline=function(r)
    if r.format=='html' then
      local id=r.text:match('<a%s+id="([^"]+)"')
      if id then return pandoc.Span({},pandoc.Attr(id)) end
    end
  end})
  if layout then
    doc=doc:walk({traverse='topdown',Figure=function(fig)
      return fig,false
    end,Para=function(p)
      local image=p.content[1]
      if not image or image.t~='Image' or not image.src:match('figures_0_4/.+%.svg$') then return nil end
      for j=2,#p.content do
        local tail=p.content[j]
        if tail.t~='Space' and not (tail.t=='RawInline' and tail.format=='html' and tail.text:match('^<!%-%-.*%-%->$')) then
          return nil
        end
      end
      return pandoc.Figure({pandoc.Plain({image})},pandoc.Caption({}))
    end})
  end
  if layout then
    doc=doc:walk({Div=function(d)
      for _,id in ipairs(layout.target_page_breaks or {}) do
        if d.identifier==id then return {pandoc.RawBlock('latex','\\clearpage'),d} end
      end
      return d
    end})
  end
  if layout then
    doc=doc:walk({Div=function(div)
      if not div.classes:includes('r1-figure') or #div.content~=2 then return nil end
      local first,second=div.content[1],div.content[2]
      if first.t~='Figure' or second.t~='Figure' then return nil end
      local content=pandoc.Blocks{}
      content:extend(first.content);content:extend(second.content)
      local caption=second.attributes['zo-explicit-caption']=='true' and second or first
      local group=pandoc.Figure(content,caption.caption,pandoc.Attr(caption.identifier))
      group.attributes['zo-explicit-caption']=caption.attributes['zo-explicit-caption']
      group.attributes['zo-keep-panels']='true'
      div.content=pandoc.Blocks{group}
      return div
    end})
  end
  local original=ids(doc);local specs={}
  local owners={};local current_view='bat-dau'
  doc:walk({Header=function(h)
    if h.level==2 then current_view=section_views[h.identifier] or current_view end
    if h.identifier~='' then owners[h.identifier]=current_view end
  end})
  for _,v in ipairs(doc.meta['r1-section-download-files'] or {}) do specs[str(v.variant)]=v end
  local part=specs[variant]
  assert(variant=='full' or variant=='student' or part,'Unknown PDF variant')
  local section='';local projected=pandoc.Blocks{}
  for _,b in ipairs(doc.blocks) do
    if b.t=='Header' and b.level==2 then section=b.identifier end
    local keep=not part or section=='nguon' or section==str(part.start)
    if variant=='student' and section=='loi-giai' then keep=false end
    -- Only the complete edition owns the opening, including all its children.
    if variant~='full' and section=='bat-dau' then keep=false end
    if section=='tai-tai-lieu' then keep=false end
    if keep then projected:insert(b) end
  end
  doc.blocks=projected
  if layout then
    local titles={}
    doc:walk({Header=function(header)
      if header.identifier~='' and str(header):match('^Nhiệm vụ%s+%d+') then
        titles[header.identifier]=str(header):match('^Nhiệm vụ%s+%d+%s+([–—-].*)')
      end
    end})
    doc=doc:walk({Para=function(para)
      local button,stop
      for index,inline in ipairs(para.content) do
        if inline.t=='Str' and inline.text=='Bấm' then button=index end
        if inline.t=='Span' and inline.attributes['data-zo-solution-return']=='inline' then stop=index;break end
      end
      if button and stop then
        local instructions=pandoc.read('Để đọc lại đề, dùng liên kết **Xem đề bài** bên dưới lời giải.','markdown')
        for index=stop,button,-1 do para.content:remove(index) end
        for index,inline in ipairs(instructions.blocks[1].content) do para.content:insert(button+index-1,inline) end
        return para
      end
    end,Div=function(div)
      if div.classes:includes('zo-block-body') then
        local grouped=pandoc.Blocks{}
        local active=false
        for _,block in ipairs(div.content) do
          local strong=block.t=='Para' and block.content[1]
          local link=strong and strong.t=='Strong' and strong.content[1]
          local target=link and link.t=='Link' and link.target:match('^#(kt%d+)$')
          if active and (target or block.t~='BulletList') then
            grouped:insert(pandoc.RawBlock('latex','\\end{minipage}\\par\\medskip'))
            active=false
          end
          if target and titles[target] then
            strong.content=pandoc.Inlines{link,pandoc.Space(),pandoc.Str(titles[target])}
            grouped:insert(pandoc.RawBlock('latex','\\begin{minipage}{\\linewidth}'))
            active=true
          end
          grouped:insert(block)
        end
        if active then grouped:insert(pandoc.RawBlock('latex','\\end{minipage}')) end
        div.content=grouped
        return div
      end
      if not div.classes:includes('r1-summary') then return nil end
      for _,block in ipairs(div.content) do
        if (block.t=='Para' or block.t=='Plain') and str(block):match('^Nhiệm vụ%s+%d+') then
          block.content:insert(1,pandoc.RawInline('latex','{\\sffamily\\bfseries '))
          block.content:insert(pandoc.RawInline('latex','}'))
        end
      end
      return div
    end})
  end
  if layout then
    doc=doc:walk({Div=function(div)
      if div.attributes['data-zo-remediation']~='bottlenecks-v1' then return nil end
      div.content=pandoc.Pandoc(div.content):walk({Table=function(tbl)
        for _,body in ipairs(tbl.bodies) do
          for _,row in ipairs(body.body) do
            local cell=row.cells[4]
            for _,block in ipairs(cell.contents) do
              if block.t=='Plain' or block.t=='Para' then
                local inlines=pandoc.Inlines{}
                for _,inline in ipairs(block.content) do
                  local label=str(inline)
                  if inline.t=='Strong' and (label=='Sau Luyện tập:' or label=='Sau Kiểm tra:' or label=='Sau Ôn lại:') and #inlines>0 then
                    if inlines[#inlines].t=='Space' then inlines:remove(#inlines) end
                    inlines:insert(pandoc.RawInline('latex','\\newline{}'))
                  elseif inline.t=='Link' then
                    local short=label:match('^(Nhiệm vụ%s+%d+)%s+[–—]') or label:match('^(Ý cuối Nhiệm vụ%s+%d+)%s+[–—]')
                    if short then inline.content=pandoc.Inlines{pandoc.Str(short)} end
                  end
                  inlines:insert(inline)
                end
                block.content=inlines
              end
            end
            row.cells[4]=cell
          end
        end
        return tbl
      end}).blocks
      return div
    end})
  end
  local retained=ids(doc)
  doc=doc:walk({Link=function(link)
    local id=link.target:match('^#(.+)$')
    if id and not retained[id] then
      assert(original[id],'Broken source PDF target: '..id)
      link.target=canonical..(layout and ('?r1-view='..(owners[id] or 'bai-hoc')) or '')..'#'..id
      link.content:insert(pandoc.Str(' (mở trên trang học liệu)'))
      return link
    end
  end})
  if layout then
    -- Apply shared table roles before traversal consumes Divs or captions.
    doc=doc:walk({Div=function(div)
      if div.classes:includes('zo-native-bbt') or div.classes:includes('r1-bbt') then
        div.attributes.bbt=div.attributes['data-bbt'] or div.attributes.bbt
        if div.identifier=='' then div.identifier=div.attributes.bbt end
        local b=print.variation(div,'du_lieu/bang_bien_thien.json',true)
        b.text='% zo-variation '..div.identifier..'\n'..'\\hypertarget{'..div.identifier..'}{}\\label{'..div.identifier..'}\n'..b.text
        return b
      end
      local spec=layout.tables[div.identifier]
      if spec then
        div.content=pandoc.Pandoc(div.content):walk({Table=function(t)
          assert(#t.colspecs==#spec.widths,'PDF table column mismatch: '..div.identifier)
          t.attributes['zo-owner']=div.identifier
          if spec.arraystretch then t.attributes['zo-arraystretch']=tostring(spec.arraystretch) end
          t.attributes['zo-widths']=table.concat(spec.widths,',')
          local total=0;for _,w in ipairs(spec.widths) do total=total+w end
          for i,w in ipairs(spec.widths) do t.colspecs[i]={pandoc.AlignLeft,w/total} end
          for _,i in ipairs(spec.center_columns or {}) do t.colspecs[i+1][1]=pandoc.AlignCenter end
          for _,i in ipairs(spec.right_columns) do t.colspecs[i][1]=pandoc.AlignRight end
          return t
        end}).blocks
      end
      return div
    end})
    -- Source H2 owns a main area; print it as a top-level section. Keep
    -- task headings on their own line instead of Pandoc's run-in fallback.
    doc=doc:walk({Header=function(h) h.level=math.max(1,h.level-1);return h end})
  end
  if layout then
    local function pdfid(id) return (id:gsub('[^A-Za-z0-9%-%_%.:]',function(c) return string.format('_%02X',string.byte(c)) end)) end
    local function anchor(n) if n.identifier and n.identifier~='' then n.identifier=pdfid(n.identifier) end;return n end
    doc=doc:walk({Header=anchor,Div=anchor,Span=anchor,Table=anchor,Image=anchor,Link=function(link)
      if link.target:sub(1,1)=='#' then link.target='#'..pdfid(link.target:sub(2)) end;return link
    end})
  end
  -- Store real anchors before the common block transform consumes Divs.
  doc=print.references(doc,layout~=nil)
  if layout then
    doc=doc:walk({Str=function(s)
      local symbols={['∞']='\\infty',['→']='\\rightarrow',['←']='\\leftarrow',['↔']='\\leftrightarrow'}
      local result=pandoc.Inlines{};local buffer='';local changed=false
      for _,code in utf8.codes(s.text) do
        local c=utf8.char(code)
        if symbols[c] then
          if buffer~='' then result:insert(pandoc.Str(buffer));buffer='' end
          result:insert(pandoc.Math('InlineMath',symbols[c]));changed=true
        else buffer=buffer..c end
      end
      if buffer~='' then result:insert(pandoc.Str(buffer)) end
      return changed and result or s
    end})
  end
  return doc
end
local function table_filter(t)
  if not latex then return nil end
  return print.table(t)
end
local function image_filter(i)
  if not latex then return nil end
  -- Quarto's fig-alt is separate from the visible figure caption.
  local alt=i.attributes['fig-alt']
  if alt and alt~='' then
    i.caption=pandoc.Inlines{pandoc.Str(alt)}
  end
  local context=layout and layout.context_figures and layout.context_figures[i.src]
  if context then
    i.attributes['zo-context-source']=i.src
    i.src=context.pdf;assert(io.open(i.src,'rb'),'Missing paired context PDF')
    i.attributes.width=string.format('%.5fpt',context.width_pt);i.attributes.height=nil
  elseif i.src:match('figures_0_4/.+%.svg$') then
    i.src=i.src:gsub('%.svg$','.pdf');assert(io.open(i.src,'rb'),'Missing paired PDF graph')
    if layout then
      local spec=assert(layout.graphs[i.src:gsub('%.pdf$','.svg')],'Unbound PDF graph: '..i.src)
      i.attributes.width=string.format('%.5fpt',spec.width_pt)
      i.attributes.height=nil
    else i.attributes.width=nil end
  end
  return i
end
local function figure_filter(fig)
  if not latex or not layout then return nil end
  local wide=false;local contextual=false
  fig:walk({Image=function(i)
    local key=i.attributes['zo-context-source'] or i.src:gsub('%.pdf$','.svg')
    local context=layout.context_figures and layout.context_figures[key]
    local spec=context or layout.graphs[key]
    if context then contextual=true end
    if spec and spec.rotate then wide=true end
  end})
  local explicit=fig.attributes['zo-explicit-caption']=='true' or contextual and #fig.caption.long>0
  if not explicit then fig.caption.long=pandoc.Blocks{} end
  do
    if fig.attributes['zo-keep-panels']=='true' and not wide then
      local panels={}
      for _,block in ipairs(fig.content) do
        panels[#panels+1]=pandoc.write(pandoc.Pandoc({block}),'latex')
      end
      local tex='\\begin{figure}[H]\n\\centering\n'..table.concat(panels,'\\par\\vspace{5pt}\n')
      if explicit then
        local caption=pandoc.write(pandoc.Pandoc(fig.caption.long),'latex'):gsub('%s+$','')
        local label=fig.identifier~='' and '\\label{'..fig.identifier..'}' or ''
        tex='% zo-explicit-figure-caption\n'..tex..'\\par\n\\captionsetup{labelformat=empty}\\caption{'..caption..'}'..label..'\n'
      else
        tex=tex..'\\par\n'
      end
      return pandoc.RawBlock('latex',tex..'\\end{figure}\n\\nopagebreak[4]')
    end
    local tex=pandoc.write(pandoc.Pandoc({fig}),'latex')
    local panels=0
    fig:walk({Image=function() panels=panels+1 end})
    if panels>1 then
      -- Independent panels retain their authored scale and stack vertically.
      -- Pandoc's default half-width minipages make explicit-width vectors
      -- overlap or extend outside the paper.
      local removed
      tex,removed=tex:gsub('\\begin{minipage}%b[]%b{}','')
      assert(removed==panels,'Unexpected independent-panel TeX layout')
      tex=tex:gsub('\\end{minipage}',function() return '\\par\\vspace{8pt}' end)
      tex=tex:gsub('\\hfill','')
    end
    -- Do not let print floats move a graph across the following explanation.
    local changed
    tex,changed=tex:gsub('\\begin{figure}%b[]',function() return '\\begin{figure}[H]' end)
    if changed==0 then tex=tex:gsub('\\begin{figure}',function() return '\\begin{figure}[H]' end) end
    if wide then tex=tex:gsub('(\\includegraphics%[[^%]]*%]%{[^}]+%})',function(image) return '\\rotatebox{90}{'..image..'}' end) end
    if explicit then
      tex=tex:gsub('\\caption',function() return '\\captionsetup{labelformat=empty}\\caption' end)
      tex='% zo-explicit-figure-caption\n'..tex
    end
    return pandoc.RawBlock('latex',tex)
  end
end
local function header_filter(h)
  if latex and not layout and h.identifier~='' then h.content:insert(1,pandoc.RawInline('latex','\\label{'..h.identifier..'}')) end
  return h
end
local function blocks_filter(blocks)
  if not latex then return nil end
  local out=pandoc.Blocks{}
  local area
  for index,b in ipairs(blocks) do
    local hide_contents=false
    if b.t=='Header' then
      if layout and b.level==1 then
        area=b.identifier
        local pagebreak=false
        for _,id in ipairs(layout.main_area_page_breaks or {'*'}) do if id=='*' or id==b.identifier then pagebreak=true end end
        if variant~='full' and variant~='student' and area=='nguon' then pagebreak=false end
        if (variant=='full' or variant=='student') and area=='sua-loi' then pagebreak=false end
        if pagebreak then out:insert(pandoc.RawBlock('latex','\\clearpage')) end
      end
      local function reserve(i)
        local h=blocks[i];local lines=8
        local configured=layout and layout.heading_reserve_lines and layout.heading_reserve_lines[h.identifier]
        if configured then assert(configured>=3 and configured<=26);return configured end
        if layout and h.attributes['data-zo-task'] then
          local chars=0
          for j=i+1,#blocks do
            if blocks[j].t=='Header' then break end
            chars=chars+(utf8.len(pandoc.utils.stringify(blocks[j])) or 0)
          end
          lines=math.max(8,math.min(20,math.ceil(chars/70)+5))
        end
        if layout and blocks[i+1] and blocks[i+1].t=='Header' then
          lines=math.max(lines,reserve(i+1)+4)
        end
        return math.min(26,lines)
      end
      local lines=layout and reserve(index) or 6
      out:insert(pandoc.RawBlock('latex','\\Needspace{'..lines..'\\baselineskip}'))
      if layout and b.identifier~='' then out:insert(pandoc.RawBlock('latex','\\zoPrepareHeading{'..b.identifier..'}')) end
    end
    -- Activity titles are body text, but must stay with their first paragraph.
    local activity_title=false
    if layout and (b.t=='Para' or b.t=='Plain') then
      local title=str(b):gsub('–','—')
      activity_title=(title:match('^Ví dụ%s+%d+%s+—') or
        title:match('^Gợi mở%s+%d+%s+—') or
        title:match('^Nhiệm vụ%s+%d+%s+—') or
        title:match('^Lời giải Nhiệm vụ%s+%d+%s+—') or
        title=='Sau khi tự làm') and true or false
      if activity_title then
        -- Titles promoted by the r1-summary pass can precede a separately anchored solution body.
        local first=b.content[1]
        local summary_title=first and first.t=='RawInline' and first.text=='{\\sffamily\\bfseries '
        local lines=summary_title and 8 or 4
        out:insert(pandoc.RawBlock('latex','\\Needspace{'..lines..'\\baselineskip}'))
      end
    end
    if layout and (b.t=='Para' or b.t=='Plain') and str(b):match('^Bảng%s+[IVX]+$') then
      out:insert(pandoc.RawBlock('latex','\\Needspace{10\\baselineskip}'))
    end
    if layout and b.t=='Header' and area=='phieu-luyen' and (variant=='full' or variant=='student') then
      local title=str(b)
      hide_contents=b.level==2 and (title:match('^Nhiệm vụ%s+%d+') or title:match('^Điểm dừng%s+%d+'))
    end
    if hide_contents then out:insert(pandoc.RawBlock('latex','\\addtocontents{toc}{\\protect\\setcounter{tocdepth}{1}}')) end
    out:insert(b)
    if hide_contents then out:insert(pandoc.RawBlock('latex','\\addtocontents{toc}{\\protect\\setcounter{tocdepth}{2}}')) end
    if activity_title or ((b.t=='Para' or b.t=='Plain') and pandoc.utils.stringify(b):match('^Nhiệm vụ%s+%d+')) then
      out:insert(pandoc.RawBlock('latex','\\nopagebreak[4]'))
    end
  end
  return out
end
local function finish(doc)
  if not latex then return nil end
  local env=setmetatable({},{__index=_G})
  assert(loadfile(pandoc.path.join({print_dir,'zo_pdf_content.lua'}),'t',env))()
  return env.Pandoc(doc)
end
return {{Pandoc=prepare},{Table=table_filter,Image=image_filter,Figure=figure_filter,Header=header_filter,Blocks=blocks_filter},{Pandoc=finish}}
